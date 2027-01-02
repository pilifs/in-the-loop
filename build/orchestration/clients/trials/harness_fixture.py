"""Deterministic local model and one shell effect, used only in the isolated harness trial."""
import json
import os
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from factory.base.problem import Problem
from factory.clients import offline_policy as policy
from factory.clients.continuity import require
from factory.clients.trial_transport import COMMAND, LAB, TREE, isolated
from cache_files import sha256

FIRST = "Submit the disposable job and commit its receipt."
SECOND = "Explain the committed job."
SUMMARY = "The shell committed one disposable job."
COMPACTED = "A line count job was committed in the first turn."
ANSWER = "The job counts the lines of the fixture."
EARLIER = "Earlier turns checked the project instructions."
FAILURE = "Inspection failed as requested"


def compaction_reply(messages):
    """Fulfil the requested summary template on the first model call."""
    heading = "## Work State"
    if messages and heading in json.dumps(messages[-1].get("content")):
        return heading + "\n\n" + COMPACTED
    return COMPACTED


def pi_history(messages):
    """Pi 1.11.0 first sums up what precedes the latest turn, if there is anything, in a request of its own."""
    content = messages[-1].get("content") or ""
    text = content if isinstance(content, str) else "".join(part.get("text", "") for part in content)
    return text.startswith("<conversation>")


def includes_prompt(messages, expected):
    """A turn stopped before any command returned can still be summarized."""
    if not isinstance(expected, str):
        return False
    last = messages[-1].get("content")
    if isinstance(last, str) and last.startswith("# Conversation\n["):
        # The Pi stand-in serializes the retained turn in its summary request.
        messages = json.loads(last.split("\n", 2)[1])
    for msg in messages:
        if msg.get("role") != "user":
            continue
        content = msg.get("content")
        text = content if isinstance(content, str) else "".join(p.get("text", "") for p in content or [])
        if sha256(text.encode()) == expected:
            return True
    return False


def git(*args):
    return subprocess.check_output(["git", *args], text=True, cwd=TREE, stderr=subprocess.PIPE).strip()


def commit(message, *files):
    """Local Git plumbing, as in event_demo. No site writer, hook or remote."""
    git("add", "--", *files)
    parent = ["-p", "HEAD"] if message != "Start fixture" else []
    revision = git("commit-tree", git("write-tree"), *parent, "-m", message)
    git("update-ref", "HEAD", revision)
    return revision


def submit_and_commit():
    isolated()
    require(not any(k in os.environ for k in ("CODEX_THREAD_ID", "CLAUDE_CODE_SESSION_ID",
            "OPENCODE_PASSWORD", "OPENCODE_SERVER_PASSWORD", "ANTIGRAVITY_CONVERSATION_ID")), "inherited identity")
    # Count starts even when a duplicate would resolve to the same job.
    with (LAB / "shells").open("a") as log:
        print("start", file=log)
    for _ in range(400):
        if (LAB / "prefix").exists():
            break
        time.sleep(.025)
    prefix = json.loads((LAB / "prefix").read_bytes())
    native = prefix.pop("native")
    if prefix["client"] == "pi":
        require(os.environ.get("PI_SESSION_ID") == native["id"]
                and os.environ.get("PI_SESSION_FILE") == native["file"], "wrong Pi producer")
    else:
        require(os.environ.get("OPENCODE_SESSION_ID") == native["id"], "wrong OpenCode producer")
    require(prefix["promptSha256"] == sha256(FIRST.encode()) and prefix["inFlight"], "wrong prompt or boundary")
    run = "single-fixture"
    scope = LAB / "scope"
    scope.write_text("0::/feature-loop-" + run + ".scope\n")
    env = dict(os.environ, VERIFY_MACHINE_CONFIG="", VERIFY_REPO=str(TREE), VERIFY_CGROUP_FILE=str(scope),
               ITL_JOB_TURN=sha256(run.encode() + b"\0" + bytes(TREE)) + ":1:1")
    (TREE / "verification").mkdir()
    (TREE / "verification/pipeline.toml").write_text('[runner]\nisolation="none"\nlink=[]\nafter_collect=[]\n'
        f'handover="off"\nmemory_floor="0"\nreadiness_dir="{LAB}/readiness"\nworkers=1\ncpus=1\nmemory="1G"\n')
    pipeline = Path(__file__).resolve().parents[4] / "jobs/pipeline.py"
    subprocess.run([sys.executable, pipeline, "submit", "--session", prefix["trace"],
                    "--title", "Count fixture lines", "--description", "Count the lines in the local fixture.",
                    "--purpose", "build", "--capability", "fixture:lines", "--phase", "build",
                    "--run", "wc -l < fixture.txt > count.txt", "--output", "count.txt",
                    "--network", "none", "--cpus", "1", "--memory", "256M", "--duration", "1m"],
                   check=True, env=env, stdout=subprocess.DEVNULL)
    job, = (TREE / "verification/jobs").rglob("*.json")
    doc = json.loads(job.read_bytes())
    who = doc["submitted"]
    require(who["session"] == prefix["trace"] and who["run"] == run and who["turn"] == {"leg": 1, "cycle": 1},
            "job attribution failed")
    prefix.update(job=doc["id"], jobPath=str(job.relative_to(TREE)), jobSha256=sha256(job.read_bytes()))
    (TREE / "receipt.json").write_text(json.dumps(prefix))
    commit("Submit one disposable job", prefix["jobPath"], "receipt.json")
    print("Committed one job.")


class Provider(BaseHTTPRequestHandler):
    """Four ordered responses shared by the two harnesses. No forwarding or general command execution."""
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        stage = self.server.stage
        if self.path != "/v1/chat/completions" or body.get("model") != "local" or stage not in ("first", "result", "compact", "resume"):
            self.server.unexpected += 1
            self.send_error(400)
            return
        self.server.stage = "result" if stage == "first" else "idle"
        self.server.calls.append(stage)
        message, finish = self.respond(stage, body)
        self.write_reply(body, stage, message, finish)

    def respond(self, stage, body):
        if stage == "first":
            require(FIRST in json.dumps(body["messages"]), "provider did not receive the first prompt")
            names = {t["function"]["name"] for t in body["tools"]}
            name = next(n for n in ("bash", "shell") if n in names)
            args = dict(command=COMMAND)
            call = dict(id="call_fixture", type="function", function=dict(name=name, arguments=json.dumps(args)))
            message, finish = dict(tool_calls=[call]), "tool_calls"
        else:
            if stage == "result":
                require("Committed one job." in json.dumps(body["messages"]), "shell did not confirm the commit")
            if stage == "compact":
                # Pi keeps the newest reply word for word beside the summary and sends only what came before it.
                context = json.dumps(body["messages"])
                require(FIRST in context and "Committed one job." in context, "compaction lost the first turn")
            if stage == "resume":
                context = json.dumps(body["messages"])
                require(SECOND in context and COMPACTED in context, "resume lost the summary or second prompt")
            content = compaction_reply(body["messages"]) if stage == "compact" else {"result": SUMMARY, "resume": ANSWER}[stage]
            message = dict(content=content)
            finish = "stop"
        return message, finish

    def write_reply(self, body, stage, message, finish):
        base = dict(id="chatcmpl-" + stage, created=1800000000, model="local")
        # A lost tool step must not cancel out a duplicate final step in an accounting check.
        index = ("first", "result", "compact", "resume").index(stage) + 1
        if stage == "result" and len(self.server.calls) > 2:
            index = len(self.server.calls)
            base["id"] += "-" + str(index)
        if stage == "compact" and len(self.server.calls) > 1 and self.server.calls[-2] == "compact":
            index += 1
        usage = dict(prompt_tokens=2000 + index, completion_tokens=100 + index, total_tokens=2100 + 2 * index)
        self.send_response(200)
        if body.get("stream"):
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            if "tool_calls" in message:
                for i, tool in enumerate(message["tool_calls"]):
                    tool["index"] = i
            for delta, reason in [(dict(role="assistant", **message), None), ({}, finish)]:
                chunk = dict(base, object="chat.completion.chunk", choices=[dict(index=0, delta=delta, finish_reason=reason)])
                if reason:
                    chunk["usage"] = usage
                self.wfile.write(("data: " + json.dumps(chunk) + "\n\n").encode())
            self.wfile.write(b"data: [DONE]\n\n")
        else:
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            choice = dict(index=0, message=dict(role="assistant", **message), finish_reason=finish)
            self.wfile.write(json.dumps(dict(base, object="chat.completion", choices=[choice], usage=usage)).encode())


class WorkerProvider(Provider):
    """One or more separately gated inspections. Never accept a command from a prompt."""
    def do_POST(self):
        try:
            super().do_POST()
        except Problem as exc:
            self.server.failure = str(exc)
            self.send_error(400)
        except (KeyError, ValueError, TypeError):
            self.server.failure = "unexpected fixture request shape"
            self.send_error(400)

    def respond(self, stage, body):
        context = json.dumps(body["messages"])
        policy.verify_context(self.server.skills, body, denied=self.server.denied, require_selected=stage == "first")
        if stage == "first":
            request = self.server.request_data
            require(json.dumps(request["prompt"])[1:-1] in context, "wrong fixture input")
            if request["fresh"]:
                text = (TREE / "CLAUDE.md").read_text().strip()
                require(json.dumps(text)[1:-1] in context, "missing project instructions")
            if self.server.after_compact:
                require(self.server.summary in context, "missing summary after compaction")
            if (retry := request.get("fixtureRetry")) and len(self.server.calls) == 1:
                self.server.stage = "first"
                return dict(content="Partial" if retry == "length" else "", fixtureRetry=retry), "stop"
        if stage in ("first", "result"):
            groups = policy.inspections(self.server.request_data["commands"])
            def call_id(step, slot):
                return f"call_{self.server.attempt}_{step}_{slot}"
            step = self.server.calls.count("result") if stage == "result" else 0
            if step:
                expected = groups[step-1]
                # Ignore earlier turns, even if they ran identical commands.
                replies = body["messages"][-len(expected):]
                require(len(replies) == len(expected), "missing fixture tool result")
                if len(expected) > 1:
                    by_id = {reply.get("tool_call_id"): reply for reply in replies}
                    keys = [call_id(step-1, slot) for slot in range(1, len(expected)+1)]
                    require(set(by_id) == set(keys), "unmatched fixture tool results")
                    replies = [by_id[key] for key in keys]
                for reply, outcome in zip(replies, expected):
                    output = json.dumps(reply.get("content"))
                    matches = ("Command aborted" in output if outcome == "cancel" else
                               self.server.document in output and (FAILURE in output) == (outcome == "fail"))
                    require(reply["role"] == "tool" and matches, "wrong fixture tool result")
            if step < len(groups):
                self.server.stage = "result"
                name = "shell" if self.server.client == "opencode" else "bash"
                require(any(t["function"]["name"] == name for t in body["tools"]), "missing fixture tool")
                calls = []
                for slot in range(1, len(groups[step]) + 1):
                    args = json.dumps(dict(command=policy.inspection(slot)))
                    calls.append(dict(id=call_id(step, slot), type="function", function=dict(name=name, arguments=args)))
                return dict(tool_calls=calls), "tool_calls"
        if stage == "compact":
            if self.server.client == "pi" and pi_history(body["messages"]):
                require(self.server.calls == ["compact"], "repeated history in compaction request")
                self.server.stage = "compact"  # its second request brings the latest turn
                return dict(content=EARLIER), "stop"
            require(self.server.document in context or includes_prompt(body["messages"], self.server.failed_prompt),
                    "missing tool evidence in compaction request")
            return dict(content="## Work State\n\n" + self.server.summary), "stop"
        require(stage == "result", "wrong fixture stage")
        return dict(content="Offline fixture verified CLAUDE.md (" + self.server.document[:12] + ")."), "stop"


def inspect_document(slot):
    isolated()
    policy.inspection(slot)
    gate = LAB / f"inspect-{slot}"
    for _ in range(400):
        if gate.is_file():
            access = json.loads(gate.read_bytes())
            gate.unlink()  # the next command must wait for its own checkpoint
            policy.check_mounts(TREE, access["mode"], policy.inventory(access["skills"]))
            if access["outcome"] == "hold":
                time.sleep(30)  # longer than the scripted client waits for a command
            if access["outcome"] == "cancel":
                print("Command aborted")
                raise SystemExit(130)  # scripted client simulates an individual cancellation
            print(sha256((TREE / "CLAUDE.md").read_bytes()))
            if access["outcome"] == "fail":
                print(FAILURE)
                raise SystemExit(17)
            return
        time.sleep(.025)
    raise Problem("unconfirmed fixture tool")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--inspect"]:
        require(len(sys.argv) in (2, 3), "unexpected inspection arguments")
        inspect_document(int(sys.argv[2]) if len(sys.argv) == 3 else 1)
    else:
        require(len(sys.argv) == 1, "unexpected trial arguments")
        submit_and_commit()
