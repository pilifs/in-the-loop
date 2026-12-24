"""Two scripted processes for the offline trial. Accept only the fixture's one shell command."""
import base64
import json
import os
import subprocess
import sys
import threading
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from factory.clients.continuity import require
from factory.clients.trial_transport import COMMAND, LAB, MODEL, TREE, isolated


def model(messages):
    conn = HTTPConnection("127.0.0.1", int(os.environ["FIXTURE_PORT"]), timeout=10)
    name = "shell" if sys.argv[1] == "serve" else "bash"
    body = dict(model="local", messages=messages, tools=[dict(function=dict(name=name))], stream=True)
    conn.request("POST", "/v1/chat/completions", json.dumps(body))
    response = conn.getresponse()
    require(response.status == 200, "provider rejected the request")
    delta = json.loads(response.readline().removeprefix(b"data: "))["choices"][0]["delta"]
    response.read()
    conn.close()
    return delta


def shell(args, **identity):
    require(args["command"] == COMMAND, "invalid fixture command")
    env = dict(os.environ, **identity)
    env.pop("OPENCODE_SERVER_PASSWORD", None)
    result = subprocess.check_output(["/bin/sh", "-c", COMMAND], text=True, env=env, timeout=18)
    return dict(role="tool", content=result)


def pi():
    def say(kind, **data):
        print(json.dumps(dict(type=kind, **data)) + "\r", flush=True)

    def option(name):
        return sys.argv[sys.argv.index(name)+1]

    file = Path(option("--session")) if "--session" in sys.argv else Path(option("--session-dir")) / "pi.jsonl"
    header = dict(type="session", version=3, id="pi:custom", cwd=str(TREE), timestamp="2026-12-24T00:00:00Z")
    entries = []
    if file.exists():
        header, *entries = map(json.loads, file.read_bytes().splitlines())

    def add(kind, **data):
        with file.open("a") as out:
            if not entries:
                print(json.dumps(header), file=out)
            row = dict(type=kind, parentId=entries[-1]["id"] if entries else None, id=f"e{len(entries)}", **data)
            print(json.dumps(row), file=out)
        entries.append(row)

    def turn(prompt):
        if not entries:
            add("message", message=dict(role="system", content="", sections={}))
        add("message", message=dict(role="user", content=[dict(type="text", text=prompt)]))
        say("agent_start")
        messages = [dict(role="system", content=e["summary"]) for e in entries if e["type"] == "compaction"]
        messages.append(dict(role="user", content=prompt))
        response = model(messages)
        base = dict(role="assistant", provider="fixture", model="local")
        if "tool_calls" in response:
            tool, = response["tool_calls"]
            args = json.loads(tool["function"]["arguments"])
            call = dict(type="toolCall", id=tool["id"], name="bash", arguments=args)
            assistant = dict(**base, content=[call], stopReason="toolUse")
            add("message", message=assistant)
            say("message_end", message=assistant)
            say("tool_execution_start", toolName="bash", toolCallId=call["id"], args=args)
            output = shell(args, PI_SESSION_ID=header["id"], PI_SESSION_FILE=str(file))
            add("message", message=dict(output, role="toolResult", toolCallId=call["id"], isError=False))
            say("tool_execution_end", toolCallId=call["id"], isError=False)
            response = model(messages+[output])
        assistant = dict(**base, content=[dict(type="text", text=response["content"])], stopReason="stop")
        add("message", message=assistant)
        say("message_end", message=assistant)
        say("agent_end")
        say("agent_settled", aborted=False)

    for line in sys.stdin.buffer:
        command = json.loads(line)
        kind = command["type"]
        if kind == "get_state":
            data = dict(sessionFile=str(file), sessionId=header["id"], isStreaming=False, isCompacting=False,
                        pendingMessageCount=0, model=dict(provider="fixture", id="local"), thinkingLevel="off")
        elif kind == "get_entries":
            leaf = entries[-1]["id"] if entries else None
            if (LAB / "different-leaf").exists():
                leaf = entries[0]["id"]
            data = dict(entries=entries, leafId=leaf)
        elif kind == "compact":
            messages = [e["message"] for e in entries if e["type"] == "message"]
            data = dict(summary=model(messages)["content"])
            add("compaction", **data)
        elif kind == "prompt":
            data = dict(disposition="started")
        else:
            raise ValueError("unexpected command")
        say("response", id=command["id"], command=kind, success=True, data=data)
        if kind == "prompt":
            threading.Thread(target=turn, args=(command["message"],), daemon=True).start()


STORE = LAB / "profile/session.json"
LOG = LAB / "profile/events.jsonl"


def emit(kind, **data):
    seq = len(LOG.read_bytes().splitlines()) if LOG.is_file() else 0
    event = dict(id=f"evt_{seq}", type="session."+kind, data=dict(sessionID="ses_fixture", **data),
                 durable=dict(aggregateID="ses_fixture", version=1, seq=seq))
    with LOG.open("a") as out:
        print(json.dumps(event), file=out)


def execute(request, compact):
    history = [json.loads(line) for line in LOG.read_bytes().splitlines()]
    mid = request["id"]
    item = dict(type="compaction" if compact else "user", payload={} if compact else dict(text=request["text"]))
    emit("inbox.enqueued", inboxID=mid, item=item)
    emit("execution.started")
    emit("inbox.delivered", inboxID=mid)
    if compact:
        emit("compaction.started", inputID=mid, reason="manual")
        context = [dict(role="assistant", content=e["data"]["text"]) for e in history
                   if e["type"] == "session.text.ended"]
        emit("compaction.ended", reason="manual", text=model(context)["content"])
    else:
        step = dict(assistantMessageID=mid+"a")
        emit("step.started", **step, model=MODEL)
        messages = [dict(role="system", content=e["data"]["text"]) for e in history
                    if e["type"] == "session.compaction.ended"]
        messages.append(dict(role="user", content=request["text"]))
        answer = model(messages)
        if "tool_calls" in answer:
            call, = answer["tool_calls"]
            args = json.loads(call["function"]["arguments"])
            key = dict(step, id=call["id"])
            emit("tool.input.started", name=call["function"]["name"], **key)
            emit("tool.called", **key, input=args)
            output = shell(args, OPENCODE_SESSION_ID="ses_fixture")
            emit("tool.success", **key, metadata=dict(status="completed", exit=0))
            emit("step.ended", **step, finish="tool-calls")
            step = dict(assistantMessageID=mid+"b")
            emit("step.started", **step, model=MODEL)
            answer = model(messages+[output])
        emit("text.ended", **step, text=answer["content"])
        emit("step.ended", **step, finish="stop")
    emit("execution.succeeded")


class Server(BaseHTTPRequestHandler):
    def parse_request(self):
        if not super().parse_request():
            return False
        expected = base64.b64encode(("opencode:" + os.environ["OPENCODE_SERVER_PASSWORD"]).encode()).decode()
        if self.headers.get("Authorization") != "Basic " + expected:
            self.send_error(401)
            return False
        return True

    def log_message(self, *args):
        pass

    def do_DELETE(self):
        require(self.path == "/api/session/ses_fixture", "wrong disposable session")
        STORE.unlink()
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        if not STORE.exists():
            return self.send_error(404)
        self.send_response(200)
        self.end_headers()
        if self.path == "/api/experimental/session/ses_fixture/log":
            for row in LOG.read_bytes().splitlines():
                self.wfile.write(b"data: " + row + b"\n\n")
        elif self.path == "/api/session/ses_fixture":
            self.wfile.write(STORE.read_bytes())
        else:
            raise ValueError("wrong OpenCode lookup")

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/session":
            require(not STORE.exists(), "duplicate session")
            data = dict(id="ses_fixture", projectID="p", time=dict(created=123), model=body["model"],
                        location=dict(directory=str(TREE)))
            STORE.write_text(json.dumps(dict(data=data)))
            emit("created", projectID="p", location=data["location"])
        else:
            require(self.path in ("/api/session/ses_fixture/prompt", "/api/session/ses_fixture/compact"), "bad path")
            data = dict(id=body["id"], sessionID="ses_fixture")
            threading.Thread(target=execute, args=(body, self.path.endswith("/compact")), daemon=True).start()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(dict(data=data)).encode())


if __name__ == "__main__":
    isolated()
    if sys.argv[1] == "serve":
        ThreadingHTTPServer(("127.0.0.1", int(sys.argv[sys.argv.index("--port")+1])), Server).serve_forever()
    else:
        pi()
