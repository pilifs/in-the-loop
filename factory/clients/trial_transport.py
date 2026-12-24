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
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path

from factory.base.problem import Problem
from factory.clients import opencode_client as oc, opencode_messages, pi_client as pi
from factory.clients.continuity import digest, locked, persist, require

# Both the direct launcher and the isolated pipeline step give this process
# a fresh home beside the two disposable worktrees.
LAB = Path.home().parent
TREE = LAB / "a"
COMMAND = shlex.join(["python3", "-I", str(Path(__file__).resolve().parents[1] / "harness_fixture.py")])
MODEL = {"providerID": "fixture", "id": "local"}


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


class Pi:
    def __init__(self, child, binding):
        self.child = child
        self.binding = binding
        self.buffer = b""
        self.events = []

    def read(self, deadline):
        # A text wrapper's read-ahead breaks select, and splitlines splits on Unicode separators.
        fd = self.child.stdout.fileno()
        while b"\n" not in self.buffer:
            left = deadline - time.monotonic()
            require(left > 0 and select.select([fd], [], [], left)[0], "Pi RPC timeout")
            chunk = os.read(fd, 65536)
            require(chunk and len(self.buffer) < 8 << 20, "Pi RPC closed or oversized record")
            self.buffer += chunk
        line, self.buffer = self.buffer.split(b"\n", 1)
        return json.loads(line.decode("utf8"))

    def send(self, command, **fields):
        key = str(uuid.uuid4())
        self.child.stdin.write(json.dumps(dict(id=key, type=command, **fields)).encode() + b"\n")
        self.child.stdin.flush()
        return key

    def request(self, command):
        key = self.send(command)
        deadline = time.monotonic() + 20
        while True:
            row = self.read(deadline)
            if row["type"] == "response":
                require(row["id"] == key and row["command"] == command and row["success"] is True,
                        "failed or unmatched Pi response to " + command)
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

    def snapshot(self, pending, live, cut=None):
        record = self.binding.record
        if cut:
            pi.history(record["native"], record["cwd"], cut, live=live)
        checkpoint, added = pi.history(record["native"], record["cwd"], record["checkpoint"],
                                       live=live)
        return checkpoint, pi.observe(added, pending, self.events)

    def run(self, operation, text, capture=None):
        self.events.clear()
        self.verify()
        pending = self.binding.begin(operation, text)
        cut = None
        if operation == "compact":
            self.request("compact")
        else:
            key = self.send("prompt", message=text)
            deadline = time.monotonic() + 30
            acknowledged = False
            while True:
                row = self.read(deadline)
                kind = row["type"]
                if kind == "response":
                    require(row["id"] == key and row["command"] == "prompt" and not acknowledged,
                            "unmatched Pi prompt response")
                    require(row["success"] is True and row["data"]["disposition"] == "started",
                            "Pi did not start the prompt")
                    if not capture:  # suppress the first successful acknowledgement
                        acknowledged = True
                    continue
                self.events.append(row)
                if kind == "tool_execution_start":
                    require(capture, "unexpected shell call")
                    cut, observation = self.snapshot(pending, self.request("get_entries"))
                    capture(cut, observation)
                if kind == "agent_settled":
                    require(capture or acknowledged, "missing Pi acknowledgement")
                    break
        state = self.request("get_state")
        pi.check_state(state, self.binding.record)
        record = self.binding.record
        require(pi.identity(state, Path(record["profile"]) / "sessions") == record["native"],
                "Pi switched during the attempt")
        live = self.request("get_entries")
        if capture:
            keep_terminal(self.binding, cut, state=state, live=live, events=self.events)
            return  # simulate a crash after settlement but before advancing the binding
        checkpoint, observed = self.snapshot(pending, live)
        self.binding.finish(checkpoint, observed)
        return observed


@contextmanager
def pi_worker(command, binding, env):
    record = binding.record
    profile = Path(record["profile"])
    sessions = profile / "sessions"
    args = ["--mode", "rpc", "--agent-dir", str(profile), "--session-dir", str(sessions),
            "--provider", "fixture", "--model", "local", "--thinking", "off", "--tools", "bash",
            "--no-approve", "--no-extensions", "--no-mcp", "--no-skills", "--no-prompt-templates"]
    if record["state"] == "creating":
        sessions.mkdir(mode=0o700)
    else:
        native = record["native"]
        require(Path(native["file"]).parent == sessions, "moved Pi session file")
        pi.history(native, record["cwd"], record["checkpoint"])
        args.extend(["--session", native["file"]])
    with process([*command, *args], record["cwd"], env) as child:
        yield Pi(child, binding)


class OpenCode:
    def __init__(self, port, password, binding):
        self.port = port
        self.auth = "Basic " + base64.b64encode(("opencode:"+password).encode()).decode()
        self.binding = binding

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

    def http(self, path, body=None, *, discard=False, method=None, page=False):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=10)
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

    def snapshot(self, native):
        path = "session/" + native["id"]
        # Read the session last. Its outcome can refer to the previous
        # execution until the server projects the new idle marker.
        messages = opencode_messages.pages(self.http, path + "/message")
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
            opencode_messages.verify(native, previous=record["checkpoint"], **self.snapshot(native))

    def run(self, operation, text, capture=None):
        self.verify()
        record = self.binding.record
        native = record["native"]
        pending = self.binding.begin(operation, text)
        body = dict(id=pending["message"])
        if operation == "prompt":
            body["text"] = text
        response = self.http("session/" + native["id"] + "/" + operation, body, discard=bool(capture))
        if not capture:
            require(response["id"] == pending["message"] and response["sessionID"] == native["id"],
                    "wrong OpenCode acknowledgement")
        deadline = time.monotonic() + 30
        cut = None
        while time.monotonic() < deadline:
            snapshot = self.snapshot(native)
            checkpoint, observed = opencode_messages.observe(native, record["checkpoint"], pending, cut=cut, **snapshot)
            if observed.call and not cut:
                require(capture and not observed.finished, "unexpected or missed OpenCode shell")
                capture(checkpoint, observed)
                cut = checkpoint
            if observed.reply or observed.compacted:
                if capture:
                    keep_terminal(self.binding, cut, **snapshot)
                    return  # same crash point as the Pi trial
                self.binding.finish(checkpoint, observed)
                return observed
            time.sleep(.04)
        raise Problem("OpenCode execution timeout")


@contextmanager
def opencode_worker(command, binding, env):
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
        yield client
