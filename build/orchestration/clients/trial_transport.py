"""Bounded transports for the isolated two-cycle trial. No live launch path."""
from __future__ import annotations

import base64
import json
import os
import re
import select
import shlex
import signal
import socket
import subprocess
import time
import uuid
from contextlib import contextmanager, suppress
from http.client import HTTPConnection, HTTPException
from pathlib import Path

from factory.base.problem import Problem
from factory.clients import offline_policy, opencode_client as oc, opencode_messages, pi_client as pi
from factory.clients.continuity import FAILED, ClientFailure, Observation, digest, locked, persist, require
from factory.clients.pi_client import pi_failure

# Both the direct launcher and the isolated pipeline step give this process
# a fresh home beside the two disposable worktrees.
LAB = Path.home().parent
TREE = LAB / "a"
COMMAND = shlex.join(["python3", "-I", str(Path(__file__).resolve().parents[3] / "build/orchestration/clients/trials/harness_fixture.py")])
MODEL = {"providerID": "fixture", "id": "local"}
# After a stop the client has this long to confirm the end. Without it the session stays blocked, so rather wait.
# The host waits longer (managed_worker.GRACE) before it kills the sandbox.
SETTLE = 5


def isolated():
    require([name for _, name in socket.if_nameindex()] == ["lo"] and Path.home() == LAB / "home"
            and Path.cwd() == TREE and not Path("/run/user").exists(), "expected the isolated trial")


def keep_terminal(binding, cut, **evidence):
    """Private fixture evidence, independent of the adapter's final binding write."""
    require(cut, "no captured tool prefix")
    persist(binding.path.with_suffix(".terminal"), dict(bound=digest(binding.record), cut=cut, **evidence))


def reconcile(folder, trace, attempt, **selection):
    """Finish a pending attempt from a saved terminal observation. No worker, transport or prompt."""
    with locked(folder, trace, recover=attempt, **selection) as binding:
        record = binding.record
        try:
            evidence = json.loads(binding.path.with_suffix(".terminal").read_bytes())
        except (OSError, ValueError):
            raise Problem("no terminal evidence for pending delivery") from None
        require(evidence.get("bound") == digest(record), "stale terminal evidence")
        native = record["native"]
        if record["client"] == "pi":
            state = evidence["state"]
            pi.check_state(state, record)
            require(pi.identity(state, Path(record["profile"]) / "sessions") == native, "wrong saved Pi session")
            live = evidence["live"]
            pi.history(native, record["cwd"], evidence["cut"], live=live)
            checkpoint, added = pi.history(native, record["cwd"], record["checkpoint"], live=live)
            result = pi.observe(added, record["pending"], evidence["events"])
        elif record["checkpoint"].get("source") == "messages":
            checkpoint, result = opencode_messages.observe(
                native, record["checkpoint"], record["pending"], info=evidence["info"],
                messages=evidence["messages"], inbox=evidence["inbox"], cut=evidence["cut"])
        else:
            require(oc.identity(evidence["info"], record["cwd"]) == native, "wrong saved OpenCode session")
            events = evidence["events"]
            oc.history(native, events, evidence["cut"])
            checkpoint, added = oc.history(native, events, record["checkpoint"])
            result = oc.observe(added, record["pending"])
        require(result.call and result.command == COMMAND, "wrong recovered shell")
        binding.finish(checkpoint, result)
        return result


@contextmanager
def process(argv, cwd, env):
    isolated()
    # Never expose server output (including startup credentials) to a worker or report.
    stderr = None if argv[1] == "-I" else subprocess.DEVNULL
    with subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=stderr, start_new_session=True) as child:
        try:
            yield child
        finally:
            child.stdin.close()
            try:
                child.wait(.2)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGTERM)
                try:
                    child.wait(1)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)


def release_calls(observed, announced, checkpoint, on_tool, record):
    """One stable snapshot can cover several starts. Release each gate exactly once."""
    new = [(key, command) for key, command in observed.running if key not in announced]
    if not new:
        return
    require(checkpoint and on_tool, "unexpected offline tool")
    record(new[-1][0])
    for key, command in new:
        on_tool(checkpoint, Observation(call=key, command=command))
        announced.add(key)


def settle(session, checkpoint, observed, transcript, evidence, **fields):
    """A stop can race the final reply. Commit only the same verified result as a normal finish."""
    require(checkpoint and (observed.reply or observed.compacted), "no verified offline result")
    if transcript:
        transcript(checkpoint, evidence, active=False, **fields)
    session.settled = observed
    session.binding.finish(checkpoint, observed)
    return observed


class Pi:
    def __init__(self, child, binding):
        self.child = child
        self.binding = binding
        self.buffer = b""
        self.events = []
        self.cut = None
        self.stopping = False
        self.abort_confirmed = False
        self.compact_id = None
        self.compact_succeeded = False

    def compact_response(self, row):
        """A stopped compact request can answer on either side of the abort acknowledgement."""
        if not self.compact_id or row.get("id") != self.compact_id:
            return False
        require(row.get("command") == "compact" and type(row.get("success")) is bool,
                "invalid Pi compaction response")
        self.compact_succeeded = row["success"]
        self.compact_id = None
        return True

    def read(self, deadline):
        # A text wrapper's read-ahead breaks select, and splitlines splits on Unicode separators.
        fd = self.child.stdout.fileno()
        while b"\n" not in self.buffer:
            left = deadline - time.monotonic()
            if left <= 0 or not select.select([fd], [], [], left)[0]:
                raise ClientFailure("error_timeout", "Pi RPC timeout")
            chunk = os.read(fd, 65536)
            require(chunk and len(self.buffer) < 8 << 20, "Pi RPC closed or oversized record")
            self.buffer += chunk
        line, self.buffer = self.buffer.split(b"\n", 1)
        row = json.loads(line.decode("utf8"))
        if row.get("type") == "extension_ui_request" and row.get("id"):
            reply = dict(type="extension_ui_response", id=row["id"], cancelled=True)
            self.child.stdin.write(json.dumps(reply).encode() + b"\n")
            self.child.stdin.flush()
        return row

    def stop(self):
        """Drain only until this process acknowledges cancellation or the deadline expires."""
        if self.stopping:
            return
        self.stopping = True
        deadline = time.monotonic() + SETTLE
        self.send("clear_queue")
        self.send("abort_retry")
        key = self.send("abort")
        while time.monotonic() < deadline:
            row = self.read(deadline)
            if row.get("type") == "response" and row.get("id") == key:
                self.abort_confirmed = row.get("command") == "abort" and row.get("success") is True
                break
            if row.get("type") != "response":
                self.events.append(row)
            else:
                self.compact_response(row)

    def send(self, command, **fields):
        key = str(uuid.uuid4())
        self.child.stdin.write(json.dumps(dict(id=key, type=command, **fields)).encode() + b"\n")
        self.child.stdin.flush()
        return key

    def request(self, command, *, timeout=20):
        key = self.send(command)
        if command == "compact":
            self.compact_id = key
            self.compact_succeeded = False
        deadline = time.monotonic() + timeout
        while True:
            row = self.read(deadline)
            if row["type"] == "response":
                if self.compact_response(row) and self.stopping:
                    continue
                require(row["id"] == key and row["command"] == command,
                        "failed or unmatched Pi response to " + command)
                require(type(row.get("success")) is bool, "invalid Pi response to " + command)
                if row["success"] is not True:
                    pi_failure(row)
                return row["data"]
            self.events.append(row)

    def verify(self):
        record = self.binding.record
        state = self.request("get_state")
        pi.check_state(state, record)
        native = pi.identity(state, Path(record["profile"]) / "sessions")
        live = self.request("get_entries")
        if record["state"] == "creating":
            require(not any(e["type"] == "message" for e in live["entries"]), "Pi session already in use")
            self.binding.identify(native, None)
        else:
            require(native == record["native"], "Pi switched sessions")
            checkpoint, added = pi.history(native, record["cwd"], record["checkpoint"], live=live)
            require(not added and checkpoint == record["checkpoint"], "Pi changed before dispatch")

    def snapshot(self, pending, live, cut=None, transcript=None, *, managed=False):
        record = self.binding.record
        if cut:
            pi.history(record["native"], record["cwd"], cut, live=live)
        checkpoint, added = pi.history(record["native"], record["cwd"], record["checkpoint"],
                                       live=live)
        def failed(phase, *, resumable=True):
            if transcript:
                transcript(checkpoint, live, active=False, failure=phase)
                if managed and resumable:
                    self.binding.finish_failure(checkpoint, phase)
        return checkpoint, pi.observe(added, pending, self.events, on_failure=failed, managed=managed)

    def final_entries(self, timeout=20):
        record = self.binding.record
        state = self.request("get_state", timeout=timeout)
        pi.check_state(state, record)
        require(pi.identity(state, Path(record["profile"]) / "sessions") == record["native"],
                "Pi switched during the attempt")
        return state, self.request("get_entries", timeout=timeout)

    def cancel(self, transcript):
        self.stop()
        _, live = self.final_entries(timeout=1)
        record = self.binding.record
        if record["pending"]["operation"] == "compact" and self.abort_confirmed and not self.compact_succeeded:
            checkpoint, added = pi.history(record["native"], record["cwd"], record["checkpoint"], live=live)
            if not added and checkpoint == record["checkpoint"]:
                # Pi's own event tells a stopped compaction from one that had failed before the stop. That failure
                # may be saved already, and a second, different end would cost the session its transcript.
                ended = [e for e in self.events if e["type"] == "compaction_end"]
                phase = "failed" if ended and ended[-1].get("aborted") is False else "cancelled"
                transcript(checkpoint, live, active=False, failure=phase)
                self.binding.finish_failure(checkpoint, phase)
                return
        checkpoint, observed = self.snapshot(record["pending"], live, self.cut, transcript, managed=True)
        return settle(self, checkpoint, observed, transcript, live)

    def run(self, operation, text, capture=None, *, submitted=None, on_tool=None, authorize=None, timeout=20,
            transcript=None):
        self.events.clear()
        self.settled = None
        self.sent = False
        self.verify()
        pending = self.binding.begin(operation, text, attempt=authorize() if authorize else None)
        self.cut = None
        self.sent = True
        if operation == "compact":
            try:
                self.request("compact", timeout=timeout)
            except ClientFailure as exc:
                # A matched RPC refusal can leave the session file unchanged.
                # A timeout or any unexplained append stays pending.
                if on_tool and transcript and exc.subtype != "error_timeout":
                    _, live = self.final_entries()
                    record = self.binding.record
                    checkpoint, added = pi.history(record["native"], record["cwd"], record["checkpoint"], live=live)
                    require(not added and checkpoint == record["checkpoint"], "unconfirmed Pi compaction")
                    transcript(checkpoint, live, active=False, failure="failed")
                    self.binding.finish_failure(checkpoint, "failed")
                raise
            if submitted:
                submitted("")
        else:
            payload = {"message": text}
            key = self.send("prompt", **payload)
            if submitted:
                submitted(payload["message"])
            deadline = time.monotonic() + (timeout if on_tool else 30)
            acknowledged = False
            announced = set()
            while True:
                row = self.read(deadline)
                kind = row["type"]
                if kind == "response":
                    require(row["id"] == key and row["command"] == "prompt" and not acknowledged,
                            "unmatched Pi prompt response")
                    if row["success"] is not True:
                        pi_failure(row)
                    if row["data"]["disposition"] == "handled":
                        raise ClientFailure("error_no_run", "Pi handled the prompt without a model turn")
                    require(row["data"]["disposition"] == "started", "Pi did not start the prompt")
                    if not capture:  # suppress the first successful acknowledgement
                        acknowledged = True
                    continue
                self.events.append(row)
                if kind == "tool_execution_start":
                    require(on_tool or (capture and not self.cut), "unexpected shell call")
                    live = self.request("get_entries")
                    previous = self.cut
                    self.cut, observation = self.snapshot(pending, live, previous, managed=on_tool is not None)
                    # get_entries itself can read more tool_execution_start events.
                    # All calls in this assistant message share the same Pi file prefix.
                    def record(call):
                        if transcript and previous != self.cut:
                            transcript(self.cut, live, active=True, call=call)
                    release_calls(observation, announced, self.cut, capture or on_tool, record)
                    require(row["toolCallId"] in announced, "missed Pi shell")
                if kind == "agent_settled":
                    require(capture or acknowledged, "missing Pi acknowledgement")
                    break
        state, live = self.final_entries()
        if capture:
            self.snapshot(pending, live, self.cut)  # reject a failed turn before saving recovery evidence
            keep_terminal(self.binding, self.cut, state=state, live=live, events=self.events)
            return  # simulate a crash after settlement but before advancing the binding
        checkpoint, observed = self.snapshot(pending, live, self.cut, transcript, managed=on_tool is not None)
        return settle(self, checkpoint, observed, transcript, live)


@contextmanager
def pi_worker(command, binding, env, *, skills=None):
    record = binding.record
    require(record["state"] in ("creating", "ready") and not record.get("pending"),
            "cannot start Pi during reconciliation")
    profile = Path(record["profile"])
    sessions = profile / "sessions"
    args = ["--mode", "rpc", "--agent-dir", str(profile), "--session-dir", str(sessions),
            "--provider", "fixture", "--model", "local", "--thinking", "off", "--tools", "bash",
            "--no-approve", "--no-extensions", "--no-mcp", "--no-skills", "--no-prompt-templates"]
    for name in skills or ():
        args.extend(["--skill", str(offline_policy.skill_path(name))])
    if record["state"] == "creating":
        sessions.mkdir(mode=0o700)
    else:
        native = record["native"]
        require(Path(native["file"]).parent == sessions, "moved Pi session file")
        pi.history(native, record["cwd"], record["checkpoint"])
        args.extend(["--session", native["file"]])
    with process([*command, *args], record["cwd"], env) as child:
        client = Pi(child, binding)
        try:
            if skills is not None:
                offline_policy.verify_registered("pi", skills, client.request("get_commands")["commands"])
            yield client
        except BaseException:
            if binding.record.get("pending"):
                with suppress(OSError, ValueError, Problem):
                    client.stop()
            raise


class OpenCode:
    def __init__(self, port, password, binding):
        self.port = port
        self.auth = "Basic " + base64.b64encode(("opencode:"+password).encode()).decode()
        self.binding = binding
        self.cut = None
        self.stopping = False

    @classmethod
    def from_startup(cls, stream, port, binding, deadline):
        """Read the owned foreground server's announcement within the startup deadline."""
        fd = stream.fileno()
        expected = f"server listening on http://127.0.0.1:{port}".encode()
        listening = False
        buffer = b""
        while True:
            left = deadline - time.monotonic()
            require(left > 0 and select.select([fd], [], [], left)[0], "OpenCode startup timeout")
            chunk = os.read(fd, 4096)
            require(chunk and len(buffer) + len(chunk) <= 16384, "invalid OpenCode startup")
            buffer += chunk
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                line = line.rstrip(b"\r")
                if line.startswith(b"server listening on "):
                    require(not listening and line.removesuffix(b"/") == expected, "unexpected OpenCode address")
                    listening = True
                elif line.startswith(b"server password "):
                    match = re.fullmatch(rb"server password ([a-zA-Z0-9_-]{43})", line)
                    require(listening and match, "invalid OpenCode startup")
                    return cls(port, match[1].decode("ascii"), binding)

    def http(self, path, body=None, *, discard=False, method=None, page=False, timeout=10):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        try:
            conn.request(method or ("GET" if body is None else "POST"), "/api/" + path,
                         None if body is None else json.dumps(body),
                         headers={"Authorization": self.auth, "Content-Type": "application/json"})
            response = conn.getresponse()
            empty = method == "DELETE" or path.endswith("/move")
            require(response.status == (204 if empty else 200), f"OpenCode HTTP {response.status}")
            raw = response.read(8 << 20)
            require(len(raw) < 8 << 20, "oversized OpenCode response")
            if empty or discard:
                return
            document = json.loads(raw)
            return document if page else document["data"]
        finally:
            conn.close()

    def ready(self):
        """The server opens its port first and answers 503 to everything until it can work."""
        conn = HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            conn.request("GET", "/api/info", headers={"Authorization": self.auth})
            status = conn.getresponse().status
        except ConnectionError:
            return False
        finally:
            conn.close()
        require(status in (200, 503), f"OpenCode HTTP {status}")
        return status == 200

    def stop(self):
        if self.stopping:
            return
        self.stopping = True
        record = self.binding.record
        path = "session/" + record["native"]["id"]
        with suppress(OSError, HTTPException, Problem):
            self.http(path + "/inbox/" + record["pending"]["message"], method="DELETE", timeout=1)
        with suppress(OSError, HTTPException, Problem):
            self.http(path + "/interrupt?resume=false", method="POST", discard=True, timeout=1)

    def observe(self, snapshot, transcript, *, managed=False):
        record = self.binding.record
        def failed(checkpoint, phase, *, resumable):
            transcript(checkpoint, snapshot["messages"], active=False, failure=phase,
                       session_tokens=snapshot["info"].get("tokens"))
            if managed and resumable:
                self.binding.finish_failure(checkpoint, phase)
        return opencode_messages.observe(record["native"], record["checkpoint"], record["pending"],
                                         cut=self.cut, on_failure=failed if transcript else None, managed=managed, **snapshot)

    def cancel(self, transcript):
        self.stop()
        deadline = time.monotonic() + SETTLE
        while time.monotonic() < deadline:
            snap = self.snapshot(self.binding.record["native"], deadline=deadline)
            if snap["messages"] and snap["messages"][-1]["type"] == "idle":
                checkpoint, observed = self.observe(snap, transcript, managed=True)
                return settle(self, checkpoint, observed, transcript, snap["messages"], session_tokens=snap["info"].get("tokens"))
            time.sleep(.04)

    def snapshot(self, native, *, deadline=None):
        path = "session/" + native["id"]
        # Read the session last. Its outcome can refer to the previous
        # execution until the server projects the new idle marker.
        messages = opencode_messages.settled(self.http, path + "/message", deadline=deadline)
        inbox = self.http(path + "/inbox")
        return dict(messages=messages, inbox=inbox, info=self.http(path))

    def move_fixture(self):
        """A move may be queued. Verify the actual session location before attempting a resume."""
        self.verify()
        native = self.binding.record["native"]
        path = "session/" + native["id"]
        destination = str(LAB / "b")
        self.http(path + "/move", {"directory": destination})
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            info = self.http(path)
            if info["location"]["directory"] == destination:
                moved = oc.identity(info, destination)
                require(moved["id"] == native["id"] and moved["created"] == native["created"],
                        "OpenCode replaced the session during the move")
                return moved
            time.sleep(.05)
        raise Problem("OpenCode did not complete the move")

    def delete_fixture(self, moved):
        path = "session/" + self.binding.record["native"]["id"]
        require(oc.identity(self.http(path), LAB / "b") == moved, "wrong disposable session after the move")
        self.http(path, method="DELETE")

    def verify(self):
        record = self.binding.record
        if record["state"] == "creating":
            data = self.http("session", dict(title="Offline fixture", model=MODEL,
                                             location=dict(directory=record["cwd"])))
            native = oc.identity(data, record["cwd"])
            checkpoint = opencode_messages.verify(native, **self.snapshot(native))
            self.binding.identify(native, checkpoint)
        else:
            native = record["native"]
            info = self.http("session/" + native["id"])
            require(oc.identity(info, record["cwd"]) == native, "changed OpenCode identity")
            last = record.get("last") or {}
            opencode_messages.verify(native, previous=record["checkpoint"], **self.snapshot(native),
                                     after_failure=last.get("phase") in FAILED, after_compact=last.get("operation") == "compact")

    def run(self, operation, text, capture=None, *, submitted=None, on_tool=None, authorize=None, timeout=30,
            transcript=None):
        self.settled = None
        self.sent = False
        self.verify()
        record = self.binding.record
        native = record["native"]
        pending = self.binding.begin(operation, text, attempt=authorize() if authorize else None)
        body = dict(id=pending["message"])
        if operation == "prompt":
            body["text"] = text
        self.sent = True
        response = self.http("session/" + native["id"] + "/" + operation, body, discard=bool(capture))
        if submitted:
            submitted(body.get("text", ""))
        if not capture:
            require(response["id"] == pending["message"] and response["sessionID"] == native["id"],
                    "wrong OpenCode acknowledgement")
        deadline = time.monotonic() + (timeout if operation == "compact" or on_tool else 30)
        self.cut = None
        announced = set()
        while time.monotonic() < deadline:
            snapshot = self.snapshot(native, deadline=deadline)
            checkpoint, observed = self.observe(snapshot, transcript, managed=on_tool is not None)
            def record(call):
                self.cut = checkpoint
                if transcript:
                    transcript(checkpoint, snapshot["messages"], active=True, call=call)
            release_calls(observed, announced, checkpoint, on_tool or (capture if not self.cut else None), record)
            if on_tool:
                # A tool can be refused without ever entering the running state.
                require(all(r.call in announced or (r.status != "completed" and r.exit_code is None)
                            for r in observed.results), "missed OpenCode shell")
            else:
                require(not observed.call or observed.call in announced, "unexpected or missed OpenCode shell")
            if observed.reply or observed.compacted:
                if capture:
                    keep_terminal(self.binding, self.cut, **snapshot)
                    return  # same crash point as the Pi trial
                return settle(self, checkpoint, observed, transcript, snapshot["messages"],
                              session_tokens=snapshot["info"].get("tokens"))
            time.sleep(.04)
        raise ClientFailure("error_timeout", "OpenCode execution timeout")


def wait_for_skills(client, skills, deadline):
    """A cold location answers before its plugins are active, with no skills, then with its own first."""
    while True:
        rows = client.http("skill")
        own = sum(map(offline_policy.built_in, rows))
        if own and len(rows) - own >= len(skills):
            return offline_policy.verify_registered("opencode", skills, rows)
        require(time.monotonic() < deadline, "incomplete OpenCode skill registry")
        time.sleep(.04)


@contextmanager
def opencode_worker(command, binding, env, *, skills=None):
    # Server startup itself can continue an interrupted execution. Only
    # offline reconciliation may open an unresolved binding.
    record = binding.record
    require(record["state"] in ("creating", "ready") and not record.get("pending"),
            "cannot start OpenCode during reconciliation")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    args = ["serve", "--hostname", "127.0.0.1", "--port", str(port)]
    env = dict(env, OPENCODE_DISABLE_MODELS_FETCH="1",
               OPENCODE_DISABLE_PROJECT_CONFIG="1", OPENCODE_DISABLE_FILEWATCHER="1")
    for key in ("OPENCODE_PASSWORD", "OPENCODE_SERVER_PASSWORD"):
        env.pop(key, None)
    with process([*command, *args], binding.record["cwd"], env) as child:
        deadline = time.monotonic() + 20
        client = OpenCode.from_startup(child.stdout, port, binding, deadline)
        while not client.ready():
            require(child.poll() is None and time.monotonic() < deadline, "OpenCode server failed to start")
            time.sleep(.04)
        try:
            if skills is not None:
                client.denied_skills = wait_for_skills(client, skills, deadline)
            yield client
        except BaseException:
            if binding.record.get("pending"):
                client.stop()
            raise
