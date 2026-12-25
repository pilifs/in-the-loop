"""Two scripted processes for the offline trial. Accept only the fixture's one shell command."""
import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import secrets
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from factory.clients import offline_policy as policy
from factory.clients.opencode_messages import CONTINUED
from factory.clients.continuity import require
from cache_files import atomic_write
from factory.clients.trial_transport import COMMAND, LAB, MODEL, TREE, isolated


STOP = threading.Event()  # the harness asked to cancel the turn at work


class Interrupted(Exception):
    """The command was stopped before it ended."""


BUILT_INS = [dict(id=n, name=n.title(), path=f"skill://{n}/SKILL.md", content=f"Bundled {n} instructions.",
                  description=f"Use the bundled {n} skill.") for n in ("opencode", "report", "browser")]


def advertised(loaded, rules):
    """Apply the fixture's last matching permission independently of the server registry."""
    candidates = {**loaded, **{row["id"]: row for row in BUILT_INS}}
    return {name: item for name, item in candidates.items()
            if next((rule["effect"] for rule in reversed(rules)
                     if rule["action"] in ("*", "skill") and rule["resource"] in ("*", name)), "ask") != "deny"}


def loaded_skills():
    if sys.argv[1] == "serve":
        config = json.loads((Path(os.environ["OPENCODE_CONFIG_DIR"]) / "opencode.json").read_bytes())
        paths = [p for root in config.get("skills", []) for p in Path(root).glob("*/SKILL.md")]
    else:
        paths = [Path(sys.argv[i + 1]) for i, arg in enumerate(sys.argv) if arg == "--skill"]
    require(all(p == policy.skill_path(p.parent.name) for p in paths), "unexpected skill location")
    return policy.inventory([p.parent.name for p in paths])


def model(messages):
    conn = HTTPConnection("127.0.0.1", int(os.environ["FIXTURE_PORT"]), timeout=10)
    name = "shell" if sys.argv[1] == "serve" else "bash"
    if os.environ.get("ITL_FIXTURE_MODE") == "inspect":
        intro = (TREE / "CLAUDE.md").read_text()
        visible = loaded_skills()
        if sys.argv[1] == "serve":
            config = json.loads((Path(os.environ["OPENCODE_CONFIG_DIR"]) / "opencode.json").read_bytes())
            visible = advertised(visible, config["permissions"])
        for skill, data in visible.items():
            intro += "\n" + skill + ": " + data["description"]
        messages = [dict(role="system", content=intro), *messages]
    body = dict(model="local", messages=messages, tools=[dict(function=dict(name=name))], stream=True)
    conn.request("POST", "/v1/chat/completions", json.dumps(body))
    response = conn.getresponse()
    require(response.status == 200, "provider rejected the request")
    # A blank line follows each event. The first chunk has the message and the last one the usage.
    first, last = [json.loads(line.removeprefix(b"data: ")) for line in response if line.startswith(b"data: {")]
    conn.close()
    return dict(first["choices"][0]["delta"], usage=last["usage"])


def opencode_counts(reply):
    if "usage" not in reply:
        return {}
    u = reply["usage"]
    return dict(tokens=dict(input=u["prompt_tokens"], output=u["completion_tokens"], reasoning=0,
                            cache=dict(read=0, write=0)), cost=0)


def session_tokens(history):
    """The real server also keeps the sum on the session itself."""
    steps = [m["tokens"] for m in history if "tokens" in m]
    return dict(**{k: sum(t[k] for t in steps) for k in ("input", "output", "reasoning")},
                cache={k: sum(t["cache"][k] for t in steps) for k in ("read", "write")})


def pi_counts(*replies):
    def tokens(key):
        return sum(r["usage"][key] for r in replies)
    return dict(input=tokens("prompt_tokens"), output=tokens("completion_tokens"), totalTokens=tokens("total_tokens"),
                reasoning=0, cacheRead=0, cacheWrite=0, cost=dict(total=0, totalFromProvider=False))


def shell(args, *, slot, **identity):
    managed = os.environ.get("ITL_FIXTURE_MODE") == "inspect"
    command = policy.inspection(slot) if managed else COMMAND
    require(args["command"] == command, "invalid fixture command")
    env = dict(os.environ, **identity)
    limit = time.monotonic() + 18
    with subprocess.Popen(["/bin/sh", "-c", command], text=True, env=env, stdout=subprocess.PIPE) as child:
        while True:
            try:
                result, _ = child.communicate(timeout=.02)
                break
            except subprocess.TimeoutExpired:
                if STOP.is_set() or time.monotonic() > limit:
                    child.kill()
                    raise Interrupted from None
    require(child.returncode == 0 or (managed and child.returncode in (17, 130)), "fixture command failed")
    return dict(role="tool", content=result, exit=child.returncode)


def run_tools(arguments, **identity):
    """Send ends in completion order. Both native stores retain call order."""
    require(arguments and (len(arguments) == 1 or os.environ.get("ITL_FIXTURE_MODE") == "inspect"),
            "unexpected fixture fan-out")
    with ThreadPoolExecutor(max_workers=min(8, len(arguments))) as workers:
        positions = {workers.submit(shell, args, slot=i+1, **identity): i for i, args in enumerate(arguments)}
        for future in as_completed(positions):
            try:
                output = future.result()
            except Interrupted:
                output = dict(role="tool", content="Command aborted", exit=130, interrupted=True)
            yield positions[future], output


def compactable(entries):
    for row in reversed(entries):
        if row["type"] == "compaction":
            if row.get("status") == "failed":
                continue
            return False
        if row["type"] == "user" or (row["type"] == "message" and row["message"]["role"] == "user"):
            return True
    return False


def pi_context(entries):
    """Keep the unanswered user message and completed tools, omitting aborted assistant text."""
    last = next((i for i in reversed(range(len(entries))) if entries[i]["type"] == "compaction"), None)
    context = []
    if last is not None:
        cut = entries[last]
        context.append(dict(role="system", content=cut["summary"]))
        first = next(i for i, entry in enumerate(entries) if entry["id"] == cut["firstKeptEntryId"])
        entries = entries[first:]
    for entry in entries:
        if entry["type"] != "message":
            continue
        message = entry["message"]
        if message["role"] == "system" or (message["role"] == "assistant"
                                           and message.get("stopReason") in ("aborted", "error")):
            continue
        context.append(message)
    return context


def pi_summary(entries):
    """Pi keeps the newest reply. It sums up everything before the latest turn first, then the start of that turn."""
    last = max((i for i, e in enumerate(entries) if e["type"] == "compaction"), default=-1)
    messages = [e["message"] for e in entries[last+1:] if e["type"] == "message" and e["message"]["role"] != "system"]
    if last >= 0:
        messages.insert(0, next(e["message"] for e in entries if e["id"] == entries[last]["firstKeptEntryId"]))
    turn = max(i for i, m in enumerate(messages) if m["role"] == "user")
    replies = []
    if turn:
        replies.append(model([dict(role="user", content="<conversation>\n" + json.dumps(messages[:turn]) + "\n</conversation>")]))
    history = replies[0]["content"] if turn else "No prior history."
    replies.append(model([dict(role="user", content="# Conversation\n" + json.dumps(messages[turn:-1]) + "\n\n# Instructions\n")]))
    return dict(summary=history + "\n\n---\n\n**Turn Context (split turn):**\n\n" + replies[-1]["content"],
                usage=pi_counts(*replies))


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
            row = dict(type=kind, parentId=entries[-1]["id"] if entries else None, id=f"e{len(entries)}",
                       timestamp=datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"), **data)
            print(json.dumps(row), file=out)
        entries.append(row)

    def turn(prompt):
        if not entries:
            add("message", message=dict(role="system", content="", sections={}))
        add("message", message=dict(role="user", content=[dict(type="text", text=prompt)]))
        say("agent_start")
        messages = pi_context(entries)
        response = model(messages)
        base = dict(role="assistant", provider="fixture", model="local")
        if response.get("fixtureRetry") == "error":
            failed = dict(base, content=[], stopReason="error", errorMessage="Fixture provider unavailable",
                          usage=pi_counts(response))
            add("message", message=failed)
            say("message_end", message=failed)
            say("agent_end", willRetry=True)
            say("agent_start")
            response = model(messages)
        while "tool_calls" in response:
            calls = [dict(type="toolCall", id=t["id"], name="bash", arguments=json.loads(t["function"]["arguments"]))
                     for t in response["tool_calls"]]
            assistant = dict(**base, content=calls, stopReason="toolUse", usage=pi_counts(response))
            add("message", message=assistant)
            say("message_end", message=assistant)
            for call in calls:
                say("tool_execution_start", toolName="bash", toolCallId=call["id"], args=call["arguments"])
            outputs = {}
            stopped = False
            for i, output in run_tools([c["arguments"] for c in calls], PI_SESSION_ID=header["id"], PI_SESSION_FILE=str(file)):
                stopped |= output.pop("interrupted", False)
                failed = output.pop("exit", 0) != 0
                if output["content"].strip() == "Command aborted" and failed:
                    output["content"] = [dict(type="text", text="Command aborted")]
                outputs[i] = dict(output, tool_call_id=calls[i]["id"]), failed
                say("tool_execution_end", toolCallId=calls[i]["id"], isError=failed)
            for i, call in enumerate(calls):
                output, failed = outputs[i]
                add("message", message=dict(role="toolResult", toolCallId=call["id"], isError=failed, content=output["content"]))
                messages.append(output)
            if stopped:
                unused = dict(input=0, output=0, cacheRead=0, cacheWrite=0, totalTokens=0, cost=dict(total=0))
                assistant = dict(**base, content=[], stopReason="aborted", errorMessage="Request was aborted", usage=unused)
                add("message", message=assistant)
                say("message_end", message=assistant)
                say("agent_end")
                say("agent_settled", aborted=True)
                return
            response = model(messages)
        assistant = dict(**base, content=[dict(type="text", text=response["content"])], stopReason="stop",
                         usage=pi_counts(response))
        add("message", message=assistant)
        say("message_end", message=assistant)
        say("agent_end")
        say("agent_settled", aborted=False)

    working = None
    for line in sys.stdin.buffer:
        command = json.loads(line)
        kind = command["type"]
        if kind == "get_commands":
            data = dict(commands=[dict(name="skill:" + name, source="skill", sourceInfo=dict(path=item["path"]),
                                       description=item["description"]) for name, item in loaded_skills().items()])
        elif kind == "get_state":
            data = dict(sessionFile=str(file), sessionId=header["id"], isStreaming=False, isCompacting=False,
                        pendingMessageCount=0, model=dict(provider="fixture", id="local"), thinkingLevel="off")
        elif kind == "get_entries":
            leaf = entries[-1]["id"] if entries else None
            if (LAB / "different-leaf").exists():
                leaf = entries[0]["id"]
            data = dict(entries=entries, leafId=leaf)
        elif kind == "compact":
            if not compactable(entries):
                say("response", id=command["id"], command=kind, success=False, error="Already compacted")
                continue
            data = pi_summary(entries)
            system = next(e["message"] for e in reversed(entries)
                          if e["type"] == "message" and e["message"]["role"] == "system")
            add("compaction", firstKeptEntryId=entries[-1]["id"], systemMessage=system, **data)
        elif kind == "prompt":
            data = dict(disposition="started")
        elif kind in ("clear_queue", "abort_retry", "abort"):
            data = {}
            if kind == "abort" and working:  # answered once the turn has settled
                STOP.set()
                working.join()
        else:
            raise ValueError("unexpected command")
        say("response", id=command["id"], command=kind, success=True, data=data)
        if kind == "prompt":
            working = threading.Thread(target=turn, args=(command["message"],), daemon=True)
            working.start()


STORE = LAB / "profile/session.json"


def snapshot():
    return json.loads(STORE.read_bytes())


def save(session):
    atomic_write(STORE, json.dumps(session), private=True)


def opencode_context(history, compact):
    """Rebuild the small fixture window and name the exchange that a summary keeps beside it."""
    boundary = next((i for i in reversed(range(len(history))) if history[i]["type"] == "compaction"
                     and history[i].get("status") != "failed"), None)
    messages = []
    active = history
    if boundary is not None:
        summary = history[boundary]
        require(summary["status"] == "completed", "unfinished fixture compaction")
        messages.append(dict(role="system", content=summary["summary"]))
        active = history[boundary + 1:]
        keep = summary.get("metadata", {}).get("keepID")
        if keep is not None:
            start = next((i for i, row in enumerate(history[:boundary]) if row["id"] == keep), None)
            require(start is not None and history[start]["type"] == "user", "missing retained fixture exchange")
            active = history[start:boundary] + active

    # The fixture exchanges fit the stock client's retention budget. It keeps the
    # newest one only when there is older work, and still sends the whole
    # conversation to be summarized (deliver in core/src/session/compaction.ts).
    keep = None
    if compact:
        inputs = [i for i, row in enumerate(active) if row["type"] == "user"]
        if len(inputs) > 1:
            keep = active[inputs[-1]]["id"]
    for row in active:
        if row["type"] == "user":
            messages.append(dict(role="user", content=row["text"]))
        elif row["type"] == "assistant":
            parts = []
            keep_parts = 0
            for part in row["content"]:
                if part["type"] == "text":
                    parts.append(part["text"])
                elif part["type"] == "tool":
                    state = part["state"]
                    require(state["status"] in ("completed", "error", "failed"), "unfinished retained fixture tool")
                    if command := state["input"].get("command"):
                        parts.append(command)
                        parts.extend(item["text"] for item in state.get("content", []) if item["type"] == "text")
                        keep_parts = len(parts)
            if row.get("error") and row["error"].get("type") != "aborted":
                parts = parts[:keep_parts]
            if parts:
                messages.append(dict(role="assistant", content="\n".join(parts)))
    return messages, keep


def execute(request, compact):
    session = snapshot()
    mid = request["id"]
    info, history = session["info"], session["messages"]
    started = info["time"].get("idle", 123) + 1
    info["time"]["busy"] = started
    session["inbox"] = []
    messages, keep = opencode_context(history, compact)

    def settle(outcome):
        history.append(dict(id=mid+"i", type="idle", outcome=outcome, time=dict(created=started+4)))
        info["time"]["idle"] = started+4
        info["tokens"] = session_tokens(history)
        info["outcome"] = outcome
        save(session)

    if compact:
        messages.append(dict(role="user", content="Summarize the conversation using this format.\n## Work State"))
        row = dict(id=mid, type="compaction", reason="manual", time=dict(created=started), status="running", summary="")
        history.append(row)
        save(session)
        answer = model(messages)
        summary = answer["content"]
        require("## Work State" in summary.splitlines(), "invalid fixture summary format")
        row.update(status="completed", summary=summary, model=info["model"], **opencode_counts(answer))
        if keep is not None:
            row["metadata"] = dict(keepID=keep)
    else:
        messages.append(dict(role="user", content=request["text"]))
        history.append(dict(id=mid, type="user", text=request["text"], time=dict(created=started)))
        save(session)
        answer = model(messages)
        index = 0
        if retry := answer.get("fixtureRetry"):
            step = dict(id=mid+"a0", type="assistant", agent="build", model=info["model"],
                        content=[], time=dict(created=started))
            history.append(step)
            if retry == "error":
                # Before any output the same step waits and starts again with the same ID.
                failure = dict(type="provider.unknown", message="Fixture provider unavailable", status=529)
                step["retry"] = dict(attempt=2, at=started+1, error=failure)
            else:
                step.update(id=mid+"retry", content=[dict(type="text", text=answer["content"])],
                            time=dict(created=started, completed=started+1),
                            finish="stop" if retry == "empty" else retry, **opencode_counts(answer))
                notice = CONTINUED[retry]
                history.append(dict(id=mid+"notice", type="synthetic", text=notice))
                messages.extend([dict(role="assistant", content=answer["content"]), dict(role="user", content=notice)])
            Server.continuation_read.clear()
            save(session)
            require(Server.continuation_read.wait(5), "reader missed the scripted continuation")
            answer = model(messages)
            if retry == "error":
                history.pop()
        while "tool_calls" in answer:
            # As over the chat protocol, all calls of the message are open before the first one starts.
            parts = [dict(type="tool", name=c["function"]["name"], id=c["id"], state=dict(status="streaming", input=""))
                     for c in answer["tool_calls"]]
            step = dict(id=mid+"a"+str(index), type="assistant", agent="build", model=info["model"], content=parts,
                        time=dict(created=started))
            history.append(step)
            save(session)
            for part, c in zip(parts, answer["tool_calls"]):
                part["state"] = dict(status="running", input=json.loads(c["function"]["arguments"]), metadata={})
                save(session)
            stopped, outputs = False, {}
            for i, output in run_tools([p["state"]["input"] for p in parts], OPENCODE_SESSION_ID=info["id"]):
                state = parts[i]["state"]
                stopped |= output.pop("interrupted", False)
                code = output.pop("exit", 0)
                state["content"] = [dict(type="text", text=output["content"])]
                if code == 130:
                    state.update(status="error", metadata=dict(interrupted=True, truncated=False),
                                 error=dict(type="tool.execution", message="Command interrupted by the user (shell ID: sh_fixture)."))
                else:
                    state.update(status="completed", metadata=dict(status="completed", exit=code))
                outputs[i] = dict(output, tool_call_id=parts[i]["id"])
                save(session)
            if stopped:
                step.update(finish="error", error=dict(type="aborted", message="Step interrupted"),
                            time=dict(created=started, completed=started+1), **opencode_counts(answer))
                return settle("interrupted")
            step.update(finish="tool-calls", time=dict(created=started, completed=started+1), **opencode_counts(answer))
            index += 1
            messages = [*messages, *(outputs[i] for i in range(len(parts)))]
            answer = model(messages)
        history.append(dict(id=mid+"b", type="assistant", agent="build", model=info["model"],
                            content=[dict(type="text", text=answer["content"])], finish="stop",
                            time=dict(created=started+2, completed=started+3), **opencode_counts(answer)))
    settle("succeeded")


class Server(BaseHTTPRequestHandler):
    starting = True
    cold = True
    continuation_read = threading.Event()

    def parse_request(self):
        if not super().parse_request():
            return False
        if self.headers.get("Authorization") != self.server.expected:
            self.send_error(401)
            return False
        return True

    def log_message(self, *args):
        pass

    def do_DELETE(self):
        if self.path.startswith("/api/session/ses_fixture/inbox/"):
            return self.send_error(404)  # The scripted server starts work immediately.
        require(self.path == "/api/session/ses_fixture", "wrong disposable session")
        STORE.unlink()
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        if self.path == "/api/info":  # as the real server: the port is open before it can work
            self.send_response(503 if Server.starting else 200)
            Server.starting = False
            return self.end_headers()
        if self.path == "/api/skill":
            # The stock server activates its plugins in the background, and it brings skills of its own.
            loaded = {} if Server.cold else loaded_skills()
            own = [] if Server.cold else BUILT_INS
            Server.cold = False
            data = own + [dict(id=name, name=name, path=item["path"], content=item["body"], description=item["description"])
                    for name, item in loaded.items()]
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(dict(data=data)).encode())
            return
        if not STORE.exists():
            return self.send_error(404)
        self.send_response(200)
        self.end_headers()
        session = snapshot()
        url = urlsplit(self.path)
        if url.path == "/api/session/ses_fixture/message":
            query = parse_qs(url.query)
            if query == {"order": ["asc"]}:
                offset = 0
            else:
                require(set(query) == {"cursor"}, "expected an opaque cursor alone")
                offset = int(query["cursor"][0].removeprefix("after/+"))
            rows = session["messages"]
            shown = rows[offset:offset+2]
            if shown and shown[-1] is rows[-1]:
                self.server.continuation = bool(shown[-1].get("retry") or shown[-1]["type"] == "synthetic")
            # The stock server offers another page after every page that has a row, the last one included.
            response = dict(data=shown, cursor={"next": f"after/+{offset+len(shown)}"} if shown else {})
        elif self.path == "/api/session/ses_fixture/inbox":
            # The reader asks for the inbox only after the message pages have settled.
            if getattr(self.server, "continuation", False):
                Server.continuation_read.set()
            response = dict(data=session["inbox"])
        elif self.path == "/api/session/ses_fixture":
            response = dict(data=session["info"])
        else:
            raise ValueError("wrong OpenCode lookup")
        self.wfile.write(json.dumps(response).encode())

    def do_POST(self):
        require(not Server.starting, "request before the server was ready")
        if self.path == "/api/session/ses_fixture/interrupt?resume=false":
            STOP.set()
            self.send_response(204)
            return self.end_headers()
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/session":
            require(not STORE.exists(), "duplicate session")
            data = dict(id="ses_fixture", projectID="p", time=dict(created=123), model=dict(body["model"], variant="default"),
                        location=dict(directory=str(TREE)))
            save(dict(info=data, messages=[], inbox=[]))
        elif self.path == "/api/session/ses_fixture/move":
            require(body == {"directory": str(LAB / "b")}, "unexpected move destination")
            session = snapshot()
            session["info"]["location"] = body
            save(session)
            self.send_response(204)
            self.end_headers()
            return
        else:
            require(self.path in ("/api/session/ses_fixture/prompt", "/api/session/ses_fixture/compact"), "bad path")
            compact = self.path.endswith("/compact")
            data = dict(id=body["id"], sessionID="ses_fixture", type="compaction" if compact else "user")
            session = snapshot()
            if compact and not compactable(session["messages"]):
                return self.send_error(400, "Nothing to compact yet")
            session["inbox"] = [data]
            save(session)
            threading.Thread(target=execute, args=(body, compact), daemon=True).start()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(dict(data=data)).encode())


if __name__ == "__main__":
    isolated()
    if sys.argv[1] == "serve":
        port = int(sys.argv[sys.argv.index("--port")+1])
        with ThreadingHTTPServer(("127.0.0.1", port), Server) as server:
            value = secrets.token_urlsafe(32)
            server.expected = "Basic " + base64.b64encode(("opencode:" + value).encode()).decode()
            print(f"server listening on http://127.0.0.1:{port}")
            print(f"server password {value}", flush=True)
            server.serve_forever()
    else:
        pi()
