"""Opt-in observation of factory client turns. No log file or reply text needed."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine/python"))
from itl_events import Events, LaunchUnavailable, event, identity
import factory_launch
from factory.clients.agy_client import agy_ended

SOURCE = "agent-client/codex"
AGY = "agent-client/agy"
CLAUDE = "agent-client/claude"
STREAM = "claude-stream"
CLIENTS = {SOURCE: "codex", AGY: "agy", CLAUDE: "claude"}
# Offline fixture events can be read as turns without qualifying as
# selections for a real job, claim, or controller leg.
OFFLINE = {"agent-client/opencode": "http", "agent-client/pi": "rpc"}
OFFLINE_CLIENTS = {s: s.split("/")[-1] for s in OFFLINE}
OBSERVED = {**CLIENTS, **OFFLINE_CLIENTS}
TOOLS = ("command_execution", "mcp_tool_call", "collab_tool_call", "web_search", "file_change")
AGY_TOOLS = {
    "run_command": "command_execution",
    "manage_task": "manage_task",
    "read_file": "file_read", "view_file": "file_read",
    "edit_file": "file_change", "replace_file_content": "file_change",
    "multi_replace_file_content": "file_change", "write_file": "file_change", "write_to_file": "file_change",
}


def agy_step(step):
    """A tool step of agy as its recording keeps it: (tool, state, how it ended). None for any other step."""
    if step.get("step_type") != "tool":
        return None
    info = step.get("tool_info") or {}
    if not isinstance(info, dict):
        return None
    name = step.get("tool_name") or info.get("name")
    state = step.get("state")
    if (not isinstance(name, str) or name not in AGY_TOOLS or info.get("name", name) != name
            or state not in ("ACTIVE", "DONE", "ERROR", "CANCELED")):
        return None
    if state == "ACTIVE":
        return name, state, None
    if state == "CANCELED":
        return name, state, "cancelled"
    if state == "ERROR" or info.get("error"):
        return name, state, "failed"
    # To agy a command that ran is done, whatever its exit status was.
    return name, state, agy_ended(info.get("output")) if name == "run_command" else "completed"


def now():
    return datetime.now(timezone.utc).isoformat()


def _conversation_id(value):
    try:
        return isinstance(value, str) and str(uuid.UUID(value)) == value
    except ValueError:
        return False


_SANDBOXES = ("workspace-write", "read-only", "danger-full-access", "unknown")
_APPROVALS = ("never", "on-request", "on-failure", "untrusted", "always-proceed", "proceed-in-sandbox", "unknown")


def launch_policy(client, argv, requested, opted_in, journal):
    """Only settings actually passed by this adapter. Never inspect a prompt for flags."""
    import tomllib
    if "agent-client/" + client in OFFLINE:
        opted_in = False
        mode, approval, granted = "workspace-write" if requested == "workspace-write" else "read-only", "never", False
    elif client == "agy":
        settings = json.loads(argv[argv.index("--settings", 3) + 1])
        mode = requested if settings["enableTerminalSandbox"] else "danger-full-access"
        approval = settings["toolPermission"]
        granted = journal is not None and f"write_file({journal})" in settings["permissions"]["allow"]
    else:
        config = {}
        # In codex_argv all -c pairs are contiguous, after -m MODEL and before -o.
        i = argv.index("-m") + 2
        while argv[i] == "-c":
            name, _, raw = argv[i + 1].partition("=")
            name = name.strip()
            if name in ("sandbox_mode", "approval_policy", "sandbox_workspace_write.writable_roots"):
                try:
                    config[name] = tomllib.loads("value=" + raw)["value"]
                except (ValueError, KeyError):
                    config[name] = raw.strip()
            i += 2
        mode, approval = config.get("sandbox_mode"), config.get("approval_policy")
        roots = config.get("sandbox_workspace_write.writable_roots")
        granted = journal is not None and isinstance(roots, list) and str(journal) in roots
    return dict(requested=requested if requested in (*_SANDBOXES, "auto") else "unknown",
                sandbox=mode if mode in _SANDBOXES else "unknown",
                approval=approval if approval in _APPROVALS else "unknown",
                journalRequested=bool(opted_in), journalGranted=bool(granted and mode == "workspace-write"))


def _claude_policy(mode):
    return dict(permissionMode=mode, requested="unknown", sandbox="unknown", approval="unknown",
                journalRequested=None, journalGranted=None)


def valid_claude_policy(row):
    data = row["data"]
    step, mode = data.get("attempt"), data.get("permissionMode")
    return (isinstance(step, str) and re.fullmatch("[a-f0-9]{32}", step) is not None
            and row.get("key") == step + "/policy" and row.get("id") == identity(CLAUDE, row["key"])
            and row.get("inputs") == [identity(CLAUDE, step + "/selection")]
            and mode in ("auto", "unknown") and data == dict(attempt=step, **_claude_policy(mode)))


def journal_access(policy):
    """Describe the exception in the effective sandbox. This never proves a successful write."""
    if policy["sandbox"] == "danger-full-access":
        return "not-needed"
    if policy["sandbox"] != "workspace-write":
        return policy["sandbox"]
    if not policy["journalRequested"]:
        return "not-requested"
    return "granted" if policy["journalGranted"] else "missing"


def active_leg(history, binding, session):
    from factory.landing.writer_ledger import fact_document
    link = history.inspect(binding)
    data = link["data"]
    if (link["kind"] != "AgentLegBound" or link["version"] != 1
            or link["source"] != "writer-run/" + data["repository"]
            or link["key"] != data["command"] or session != data["session"]):
        raise ValueError("expected this factory session's controller binding")
    # The factory can continue the same session under another reservation.
    end = fact_document(data["repository"], "AgentLegEnded", "run/" + data["run"], data["command"], {})
    if history.lookup([identity("writer/" + data["repository"], end["id"])]):
        raise ValueError("controller exit already observed")
    return data


class Recording:
    """One physical attempt, even when the launcher or unbound attempt number repeats."""

    def __init__(self, env, cwd, session, number, given):
        client = given.get("client", "codex")
        self.source = "agent-client/" + client
        if self.source in OFFLINE and env.get("ITL_EVENT_LEG"):
            raise ValueError("offline workers cannot join a controller leg")
        self.worker = None
        if self.source in OFFLINE and "workerAttempt" in given:
            attempt = given["workerAttempt"]
            if not isinstance(attempt, str) or not re.fullmatch("[0-9a-f]{32}", attempt):
                raise ValueError("invalid worker attempt")
            launch = ("ITL_EVENT_CLI", "ITL_EVENT_INVOCATION", "ITL_EVENT_START", "ITL_EVENT_SESSION")
            if env.get("ITL_HOOKS") != "off" and all(env.get(key) for key in launch):
                self.worker_launch = {key: env[key] for key in launch}
                self.worker = dict(trace=session, number=number, commands=list(given["commands"]))
                self.worker_tools = {}
        else:
            attempt = env.get("ITL_EVENT_INVOCATION") if self.source == CLAUDE else uuid.uuid4().hex
        roster_error = None
        if env.get("ITL_EVENT_LEG") and env.get("ITL_EVENT_ATTEMPT_ROSTER"):
            try:
                import observation_roster
                observation_roster.save(cwd, env, client=client, session=session, number=number,
                    promptSha256=given["prompt"]["sha256"], legBinding=env["ITL_EVENT_LEG"],
                    invocation=env["ITL_EVENT_INVOCATION"], selection=identity(self.source, attempt + "/selection"))
            except Exception as exc:
                roster_error = factory_launch.roster_error(exc)
                print("ITL client attempt roster gap", file=sys.stderr)
        self.history, invocation = Events.launched(cwd, timeout=factory_launch.OBSERVER_TIMEOUT)
        if self.source not in OBSERVED:
            raise ValueError("unknown client")
        # A step can name the conversation before the first binding.
        # Only the launcher's own successful bind establishes ThreadBound.
        self.conversation = given["resumed"] if self.source == AGY else None
        if self.conversation and not _conversation_id(self.conversation):
            raise ValueError("expected an agy conversation UUID")
        self.thread = None
        # The Claude loop runs exactly one exec per invocation. Its finishing
        # process finds that selection by ID without a second state file.
        self.attempt = invocation if self.source == CLAUDE else attempt
        self.rows = []
        self.pending = {}
        self.index = 0
        self.bound = None
        self.prompt = given["prompt"]["sha256"]
        selected = dict(invocation=invocation, session=session, number=number,
                        model=given["model"], effort=given["effort"], resume=given["resumed"],
                        promptSha256=self.prompt, run=env.get("ITL_EVENT_RUN"), phase=env.get("ITL_EVENT_PHASE"))
        if roster_error:
            selected["rosterError"] = roster_error
        if self.source == CLAUDE:
            selected["purpose"] = given["purpose"]
        binding = env.pop("ITL_EVENT_LEG", None)
        if binding:
            data = active_leg(self.history, binding, session)
            if any(selected[k] and selected[k] != data.get(k) for k in ("run", "phase")):
                raise ValueError("expected this controller run and phase")
            if env.get("ITL_EVENT_LOOP_MARKER"):
                from loop_events import context
                selected.update(context(env, invocation))
            selected.update(run=data["run"], phase=data.get("phase"), legBinding=binding)
        self.selection = self.add("selection", "ContextSelected", selected,
                                  invocation, env.get("ITL_EVENT_INPUT"), binding, at=given["started"])
        if self.source == CLAUDE:
            # exec replaces this adapter. Persist the policy with its selection.
            self.add("policy", "LaunchPolicy", _claude_policy(given.get("permissionMode", "unknown")), self.selection)
        try:
            self.flush()
        except LaunchUnavailable:
            # Claude confirmation needs stdout from this exact invocation.
            # Never relax a controller binding or transfer it across journals.
            if binding or self.source == CLAUDE:
                raise
            self.history = Events(cwd, self.history.executable, timeout=factory_launch.OBSERVER_TIMEOUT)
            selection, = self.rows
            selection["data"].update(invocation=None, launch="unconfirmed")
            selection["inputs"] = []
            self.flush()
            env.pop("ITL_EVENT_INVOCATION", None)
            env.pop("ITL_EVENT_START", None)
            self.worker = None
            factory_launch.warn()
        # Only a durable reference goes to the child. It may submit jobs
        # before we observe the new process or hear a thread ID.
        env["ITL_EVENT_INPUT"] = self.selection
        if binding and env.get("ITL_EVENT_LOOP_MARKER"):
            try:
                from loop_events import notify
                notify(env, self.history, invocation, binding, CLIENTS[self.source], self.selection)
            except Exception:
                print("ITL loop observation unavailable", file=sys.stderr)

    def add(self, suffix, kind, data, *inputs, at=None):
        key = self.attempt + "/" + suffix
        self.rows.append(event(self.source, key, kind, dict(attempt=self.attempt, **data),
                               inputs=dict.fromkeys(i for i in inputs if i), occurred=at or now()))
        return identity(self.source, key)

    def flush(self):
        self.history.append(self.rows)
        self.rows.clear()

    def policy(self, client, argv, requested, opted_in, journal):
        # Batch with ContextSupplied or LaunchFailed, without another CLI round trip.
        self.add("policy", "LaunchPolicy", launch_policy(client, argv, requested, opted_in, journal), self.selection)

    def supplied(self, via="argv", prompt_digest=None):
        if via != OFFLINE.get(self.source, "argv") or (via != "argv" and prompt_digest != self.prompt):
            raise ValueError("unconfirmed prompt delivery")
        self.delivery = self.add(via, "ContextSupplied", dict(promptSha256=self.prompt, via=via), self.selection)
        self.flush()

    def failed(self):
        self.add("result", "LaunchFailed", {}, self.selection)
        self.flush()

    def _interrupt(self, stage):
        # Only a local identity check can end observation this way. Write
        # the safe prefix and its boundary together. Never retry an append
        # whose outcome is unknown.
        self.add("interruption", "TurnObservationInterrupted",
                 dict(stage=stage, reason="unconfirmed-identity"), self.bound or self.delivery)
        self.flush()
        raise ValueError("unconfirmed client identity")

    def check_conversation(self, thread, stage):
        if self.conversation == thread:
            return
        if self.conversation or not _conversation_id(thread):
            self._interrupt(stage)
        self.conversation = thread

    def binding(self, thread, stage="init"):
        if self.source == AGY:
            self.check_conversation(thread, stage)
        if thread == self.thread:
            return
        if self.bound or not isinstance(thread, str) or not thread:
            self._interrupt(stage)
        self.thread = thread
        self.bound = self.add("binding", "ThreadBound", dict(thread=thread), self.delivery)
        self.flush()

    def step(self, step, envelope=None):
        """Observe an agy step without matching by display order."""
        if not (known := agy_step(step)):
            return
        name, state, status = known
        for conversation in (envelope, step.get("conversation_id")):
            if not conversation:
                continue
            if self.thread and conversation != self.thread:
                return  # A different conversation's tool cannot belong to this binding.
            self.check_conversation(conversation, "step")
        index = step.get("step_index")
        handle = (self.conversation, name, index) if type(index) is int and index >= 0 else None
        self._tool(AGY_TOOLS[name], handle, state == "ACTIVE", status)

    def item(self, kind, item):
        tool = item.get("type")
        if tool not in TOOLS:
            return
        handle = (tool, item["id"]) if isinstance(item.get("id"), str) and item["id"] else None
        return self._tool(tool, handle, kind == "item.started", item.get("status"), item.get("exit_code"))

    def _tool(self, tool, handle, opening, status, code=None):
        self.index += 1
        data = dict(tool=tool, position=self.index)
        if self.worker:
            if (not self.bound or tool != "command_execution" or not handle
                    or not re.fullmatch("[0-9a-f]{64}", handle[1])):
                raise ValueError("invalid worker call")
            call = handle[1]
            if opening:
                if call in self.worker_tools:
                    raise ValueError("reused worker call")
                data["workerCall"] = call
        # Provider item IDs are local to the attempt. Never store commands,
        # tool arguments, file names, arbitrary status text or output.
        if opening:
            ref = self.add(str(self.index), "ToolStarted", data, self.bound or self.delivery)
            if handle:
                # Repeated open IDs have no unambiguous partner.
                self.pending[handle] = None if handle in self.pending else ref
            if self.worker:
                # The host can only use a start reference after it is durable.
                self.flush()
                self.worker_tools[call] = dict(start=ref)
                return ref
        else:
            if type(code) is int:
                data["exit"] = code
            if status in ("completed", "failed", "cancelled"):
                data["status"] = status
            # Once ambiguous, an ID stays ambiguous for this attempt.
            start = self.pending.pop(handle) if self.pending.get(handle) else None
            finish = self.add(str(self.index), "ToolFinished", data, self.bound or self.delivery, start)
            if self.worker:
                if not start or self.worker_tools[call]["start"] != start:
                    raise ValueError("unmatched worker finish")
                self.worker_tools[call].update(finish=finish, status=status, exit=code)
        if len(self.rows) >= 128:
            self.flush()

    def worker_checkpoint(self, state, attempt_id):
        """Only the host submits verified worker facts. The sandbox gets no journal access."""
        if not self.worker or not self.bound or not self.worker_tools:
            return
        if self.rows:
            self.flush()
        try:
            from factory.clients.offline_transcript import worker_checkpoint
            if (str(uuid.UUID(hex=self.attempt)) != attempt_id or os.environ.get("ITL_HOOKS") == "off"
                    or any(os.environ.get(k) != v for k, v in self.worker_launch.items())):
                return
            payload = worker_checkpoint(OFFLINE_CLIENTS[self.source], cwd=self.history.root, state=state,
                                        attempt=attempt_id, prompt=self.prompt, thread=self.thread,
                                        tools=self.worker_tools, **self.worker)
            subprocess.run([self.history.executable, "events", "worker-checkpoint"], cwd=self.history.root,
                           input=json.dumps(payload, allow_nan=False, separators=(",", ":")).encode(),
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=factory_launch.OBSERVER_TIMEOUT, check=True)
        except Exception:
            # A missing observer, including an older CLI, must not change
            # the client result, repeat the turn or suppress ClientAttempt.
            print("ITL worker checkpoint unavailable", file=sys.stderr)

    def finished(self, code, subtype):
        self.add("result", "ClientAttempt", dict(exit=code, outcome=subtype),
                 self.bound or self.delivery)
        self.flush()


def observed_claude(row, step):
    return (row["source"] == STREAM and row["kind"] == "TurnObserved" and row["version"] == 1
            and row["key"] == step and row["inputs"] == [step] and row.get("stdout") == step
            and row["data"].get("basis") == "stdout")


def valid_progress(row):
    data = row["data"]
    step = data.get("attempt")
    if (row["source"] != CLAUDE or not isinstance(step, str) or not re.fullmatch("[a-f0-9]{32}", step)
            or set(data) != {"attempt", "ordinal", "started", "finished", "results", "eof"}
            or type(data["eof"]) is not bool
            or any(type(data[k]) is not int or not 0 <= data[k] < 2**63
                   for k in ("ordinal", "started", "finished", "results"))):
        return False
    key = f'{step}/progress/{data["ordinal"]}'
    return (0 < data["ordinal"] <= 512 + int(data["eof"]) and row.get("key") == key and row.get("id") == identity(CLAUDE, key)
            and len(row.get("inputs", ())) == 3 and row["inputs"][:2] == [identity(CLAUDE, step + "/selection"), step])


def _progress(row, report):
    data = row["data"]
    old = report.get("progress") or {}
    if (report.get("client") != "claude" or not report.get("legBinding") or report["attempt"] != data["attempt"]
            or row["inputs"] != [report["selection"], report["invocation"], report["legBinding"]]
            or old.get("eof") or data["ordinal"] <= old.get("ordinal", 0)
            or any(data[k] < old.get(k, 0) for k in ("started", "finished", "results"))):
        return False
    report["progress"] = dict(event=row["id"], comparison="partial", **{k: data[k] for k in (
        "ordinal", "started", "finished", "results", "eof")})
    return True


def _stream_status(report, streams, failures):
    step = report["invocation"]
    if step in failures:
        report["captureFailure"] = failures[step]
    if not report.get("stream"):
        if report["result"] and report["result"]["outcome"] == "LaunchFailed":
            return "launch-failed"
        if step in failures:
            return "capture-failed"
        return "awaiting-confirmation" if identity(STREAM, step) in streams else "awaiting-verification"
    if (progress := report.get("progress")) and progress["eof"]:
        # Count each opening and closing separately, including unpaired calls.
        matches = (sum(t.get("start") is not None for t in report["tools"]) == progress["started"]
                   and sum(t.get("finish") is not None for t in report["tools"]) == progress["finished"])
        parts = streams[report["stream"]][2]
        if parts:
            matches &= (isinstance(parts, list) and all(isinstance(p, dict) for p in parts)
                        and sum(p.get("resultLine") is not None for p in parts) == progress["results"])
        elif (report["result"] or {}).get("outcome") in ("success", "error_during_execution"):
            matches &= progress["results"] == 1
        elif matches:
            # A single unknown outcome can also mean EOF without a result.
            return "verified"
        progress["comparison"] = "match" if matches else "mismatch"
    return "verified"


def _tool(report, tools, row):
    data, ident = row["data"], row["id"]
    if row["kind"] == "ToolStarted":
        tool = dict(tool=data["tool"], start=ident, finish=None)
        tools[report["selection"], ident] = tool
        report["tools"].append(tool)
        return
    start = (report["selection"], row["inputs"][1]) if len(row["inputs"]) == 2 else None
    tool = tools.pop(start) if start in tools and tools[start]["tool"] == data["tool"] else None
    if tool is None:
        tool = dict(tool=data["tool"], start=None)
        report["tools"].append(tool)
    tool.update(finish=ident, status=data.get("status"), exit=data.get("exit") if row["source"] == SOURCE else None)


def _valid_attempt(data):
    value = data.get("attempt")
    return (isinstance(value, str) and bool(value)) or type(value) is int


def valid_selection(row):
    data = row["data"]
    binding = data.get("legBinding")
    if row["source"] in OFFLINE and (binding is not None or data.get("model") != "fixture/local"
                                    or data.get("effort") != "low" or not _conversation_id(data.get("session"))):
        return False
    if "rosterError" in data and data["rosterError"] not in ("denied", "unconfirmed"):
        return False
    if not _valid_attempt(data) or not isinstance(data.get("session"), str) or not data["session"]:
        return False
    if data.get("invocation") is None:
        return (row["source"] in (SOURCE, AGY, *OFFLINE) and data.get("launch") == "unconfirmed"
                and "invocation" in data and not row["inputs"] and binding is None
                and row["key"] == f'{data["attempt"]}/selection')
    return ("launch" not in data and isinstance(data["invocation"], str) and row["inputs"][:1] == [data["invocation"]]
            and (binding is None or (binding in row["inputs"][1:] and isinstance(data.get("run"), str))))


def _readable(row):
    """Reject unusable labels before a row can consume a start or change a binding."""
    kind, data = row["kind"], row["data"]
    if kind == "ContextSelected":
        return valid_selection(row)
    if not row["inputs"] or not _valid_attempt(data):
        return False
    if kind == "LaunchPolicy":
        if row["source"] == CLAUDE:
            return valid_claude_policy(row)
        if row["source"] in OFFLINE:
            policy = launch_policy(OBSERVED[row["source"]], [], data.get("requested"), False, None)
            if data.get("requested") not in ("read-only", "auto", "workspace-write") or data != dict(attempt=data["attempt"], **policy):
                return False
        return (row["source"] in (SOURCE, AGY, *OFFLINE) and len(row["inputs"]) == 1
                and row["key"] == f'{data["attempt"]}/policy'
                and data.get("sandbox") in _SANDBOXES and data.get("requested") in (*_SANDBOXES, "auto")
                and data.get("approval") in _APPROVALS and type(data.get("journalGranted")) is bool
                and type(data.get("journalRequested")) is bool
                and (not data["journalGranted"] or (data["journalRequested"] and data["sandbox"] == "workspace-write")))
    if kind == "TurnObservationInterrupted":
        return (row["source"] in (SOURCE, AGY) and len(row["inputs"]) == 1
                and data.get("reason") == "unconfirmed-identity"
                and data.get("stage") in ("init", "step", "result")
                and row["key"] == f'{data["attempt"]}/interruption')
    if kind in ("ThreadBound", "ClientAttempt", "LaunchFailed", "ContextSupplied"):
        expected = 2 if row["source"] == CLAUDE and kind == "ContextSupplied" else 1
        if len(row["inputs"]) != expected:
            return False
    if kind == "ThreadBound":
        return isinstance(data.get("thread"), str) and bool(data["thread"])
    if kind in ("ToolStarted", "ToolFinished"):
        return (isinstance(data.get("tool"), str) and bool(data["tool"])
                and isinstance(data.get("status", ""), str))
    if kind in ("LaunchFailed", "ClientAttempt"):
        return isinstance(data.get("outcome", kind), str)
    return True


TURN_SOURCES = (*OBSERVED, STREAM, "agent", "agent-client", "jobs/batch", "jobs/direct", "capture")


def turns(rows, *, on_gap=None):
    """Match only explicit attempt inputs. No binding file or transcript reconstruction."""
    def gap(row):
        if on_gap is None:
            raise ValueError("invalid client observation")
        on_gap(row)

    reports = []
    owners, tools, results, cuts = {}, {}, {}, {}
    streams, failures = {}, {}
    legacy = {}  # supplied prompt -> first result, or None after a conflict
    for row in rows:
        if row["version"] != 1:
            continue
        source, kind, data, ident = row["source"], row["kind"], row["data"], row["id"]
        if source == STREAM:
            # Keep the recorder's observations separate until the loop
            # confirms the exact stream, selected invocation and session.
            if kind == "ToolCaptureFailed":
                step = row.get("stdout")
                if isinstance(step, str) and row["key"] == step + "/stdout" and row["inputs"] == [step]:
                    failures[step] = ident
            elif observed_claude(row, row["key"]):
                streams[ident] = (row["key"], [], data.get("turns"))
            elif kind in ("ToolStarted", "ToolFinished") and row["inputs"]:
                stream = streams.get(row["inputs"][0])
                if stream and row.get("stdout") == stream[0]:
                    stream[1].append(row)
            continue
        if (source, kind) in (("jobs/direct", "JobSubmitted"), ("jobs/batch", "BatchSubmitted")):
            for ref in row["inputs"]:
                # One request can cite both selection and delivery of the same context.
                if (ref in owners and owners[ref].get("client") not in OFFLINE_CLIENTS.values()
                        and owners[ref]["submissions"][-1:] != [ident]):
                    owners[ref]["submissions"].append(ident)
            continue
        if source == "capture" and kind == "SessionCaptured":
            if not all(k in data for k in ("session", "bytes", "lines", "generation", "sha256", "sourceEnd")):
                gap(row)
                continue
            cuts[ident] = row
            # The first demo recorded the factory session and linked directly.
            for ref in row["inputs"]:
                report = results.get(ref)
                if report and report["session"] == data.get("session"):
                    report["captures"].append(ident)
            continue
        if source == "capture" and kind == "CaptureLinked":
            if len(row["inputs"]) != 2 or data.get("basis") != "declared":
                continue
            result, ref = row["inputs"]
            report, cut = results.get(result), cuts.get(ref)
            if (report and cut and report.get("binding") and report["thread"]
                    and report["thread"] == cut["data"]["session"]):
                report["captures"].append(ref)
                report["captureDetails"].append(dict(
                    event=ref, link=ident, basis="declared", cutId=cut["key"],
                    **{k: cut["data"][k] for k in ("bytes", "lines", "generation", "sha256", "sourceEnd")}))
            continue
        if source == "agent" and kind == "ContextSupplied":
            if not isinstance(data.get("session"), str) or not data.get("invocation"):
                gap(row)
                continue
            if row["inputs"][:1] != [data["invocation"]]:
                continue
            # The original receiving adapter knew the supplied prompt but
            # did not observe a separate selection or tool stream.
            selected = {k: v for k, v in data.items() if k in ("invocation", "session", "run", "phase", "promptSha256")}
            report = dict(selected, selection=None, supplied=ident, thread=None, resume=None, number=None,
                          result=None, tools=[], submissions=[], captures=[])
            reports.append(report)
            owners[ident] = report
            continue
        if source == "agent-client" and kind == "ClientAttempt" and row["inputs"]:
            report = owners.get(row["inputs"][0])
            if (not isinstance(data.get("outcome"), dict)
                    or not all(k in data for k in ("session", "invocation", "promptSha256", "attempts", "thread", "resumed"))):
                gap(row)
                continue
            if (report and report["selection"] is None and report["session"] == data["session"]
                    and report["invocation"] == data["invocation"]
                    and report.get("promptSha256") == data["promptSha256"]):
                supplied = report["supplied"]
                if supplied in legacy:
                    first = legacy[supplied]
                    if first is not None:
                        if first["id"] == ident and json.dumps(first, sort_keys=True) == json.dumps(row, sort_keys=True):
                            continue
                        # The old adapter had no separate binding to decide
                        # between results. Drop both earlier and future links.
                        legacy[supplied] = None
                        results.pop(first["id"])
                        report.update(number=None, thread=None, resume=None, result=None, captures=[])
                        gap(first)
                    gap(row)
                    continue
                legacy[supplied] = row
                report.update(number=data["attempts"], thread=data["thread"], resume=data["resumed"])
                outcome = {k: v for k, v in data["outcome"].items() if k in ("ended", "exit", "result")}
                report["result"] = dict(event=ident, outcome="binding snapshot", **outcome)
                results[ident] = report
            continue
        if source == CLAUDE and kind == "TurnProgress":
            if not valid_progress(row):
                gap(row)
            elif (report := owners.get(row["inputs"][0])) and not _progress(row, report):
                gap(row)
            continue
        if (source not in OBSERVED or kind not in (
                "ContextSelected", "ContextSupplied", "ThreadBound", "ToolStarted", "ToolFinished",
                "LaunchFailed", "ClientAttempt", "TurnObservationInterrupted", "LaunchPolicy")):
            continue
        if not _readable(row):
            gap(row)
            continue
        attempt = data["attempt"]
        if kind == "ContextSelected":
            names = ("attempt", "invocation", "launch", "session", "number", "model", "effort", "resume",
                     "promptSha256", "run", "phase", "purpose", "legBinding", "itlSession", "cycle", "rosterError")
            selected = {k: v for k, v in data.items() if k in names}
            report = dict(selected, client=OBSERVED[source], selection=ident, inputs=row["inputs"][1:],
                          supplied=None, thread=None, result=None, binding=None, tools=[],
                          submissions=[], captures=[], captureDetails=[])
            reports.append(report)
            owners[ident] = report
            continue
        report = owners.get(row["inputs"][0])
        if not report or report.get("client") != OBSERVED[source] or report.get("attempt") != attempt:
            continue
        parent = row["inputs"][0]
        if kind == "LaunchPolicy":
            if parent != report["selection"] or report["supplied"] or report["result"] or "policy" in report:
                gap(row)
                continue
            report["policy"] = dict(event=ident, journalAccess=journal_access(data), **{k: data[k] for k in (
                "requested", "sandbox", "approval", "journalRequested", "journalGranted")})
            if source == CLAUDE:
                report["policy"]["permissionMode"] = data["permissionMode"]
            continue
        if kind in ("ContextSupplied", "LaunchFailed"):
            if parent != report["selection"]:
                continue
        elif parent != report["supplied"] and parent != report["binding"]:
            continue
        # Capture links resolve the exact result through this report. Once
        # complete, a sibling binding must never change what it confirmed.
        # Job submissions and captures can still arrive independently.
        if (report["result"] is not None or "interruption" in report
                or (kind in ("ContextSupplied", "LaunchFailed") and report["supplied"] is not None)
                or (kind == "ThreadBound" and report["binding"] is not None)):
            gap(row)
            continue
        if kind == "ContextSupplied":
            if source in OFFLINE:
                if (data.get("via") != OFFLINE[source] or not data.get("promptSha256")
                        or data["promptSha256"] != report.get("promptSha256")):
                    gap(row)
                    continue
                report["via"] = data["via"]
            if source == CLAUDE:
                stream = streams.get(row["inputs"][1])
                if (not stream or stream[0] != report["invocation"] or attempt != stream[0]
                        or not data.get("promptSha256") or data["promptSha256"] != report.get("promptSha256")):
                    continue
                report["stream"] = row["inputs"][1]
                for item in stream[1]:
                    _tool(report, tools, item)
            report["supplied"] = ident
            owners[ident] = report
        elif kind == "ThreadBound" and parent == report["supplied"]:
            if source in OFFLINE and (not _conversation_id(data["thread"])
                                      or report.get("resume") not in (None, data["thread"])):
                gap(row)
                continue
            if source == CLAUDE and data["thread"] != report["session"]:
                continue
            report["thread"] = data["thread"]
            report["binding"] = ident
            owners[ident] = report
        elif kind in ("ToolStarted", "ToolFinished") and source != CLAUDE:
            _tool(report, tools, row)
        elif kind == "TurnObservationInterrupted":
            if parent != (report["binding"] or report["supplied"]):
                gap(row)
                continue
            report["interruption"] = dict(event=ident, stage=data["stage"], reason=data["reason"])
        elif kind in ("LaunchFailed", "ClientAttempt"):
            if kind != "ClientAttempt" or row["inputs"][0] != report["binding"]:
                report["binding"] = None
            report["result"] = dict(event=ident, outcome=data.get("outcome", kind))
            if "exit" in data:
                report["result"]["exit"] = data["exit"]
            if source == CLAUDE:
                if "loopStatus" in data:
                    report["result"]["loopStatus"] = data["loopStatus"]
                # Only the confirmed stdout carries these positions. Several
                # provider results still belong to one selection and attempt.
                if "stream" in report and (parts := streams[report["stream"]][2]):
                    report["result"]["providerTurns"] = parts
            if source not in OFFLINE:
                results[ident] = report
    for report in reports:
        if report.get("client") == "claude":
            report["streamStatus"] = _stream_status(report, streams, failures)
    return reports


def describe_plans(turn, indent, *, detailed=True):
    for action in turn.get("planActions", ()):
        print(indent + action["kind"], json.dumps(action["case"]), "revision", action["revision"], action["event"])
        print(indent + "  registration", action["registration"], "·", len(action["claims"]), "claims")
        if "blocker" in action:
            print(indent + "  registered blocker", action["blocker"])
        if not detailed:
            continue
        for run in action["executions"]:
            print(indent + "  matching execution", run["job"], run["event"])
        for claim in action["claims"]:
            print(indent + "  claim", json.dumps(claim["claim"]), claim["event"])
            if not claim["judgments"]:
                print(indent + "    no recorded review")
            for answer in claim["judgments"]:
                formal = " · formal " + answer["formalConclusion"] if "formalConclusion" in answer else ""
                if "formal" in answer:
                    formal = " · formal " + json.dumps(answer["formal"])
                print(indent + "    " + answer.get("side", answer["role"]), answer["status"] + formal, answer["event"])
                for ref in answer.get("acceptedReviews", ()):
                    print(indent + "      accepted review", ref)


def describe_submissions(turn, indent):
    by_submission = {}
    for job in turn.get("jobs", ()):
        by_submission.setdefault(job["submission"], []).append(job)
    for ref in turn["submissions"]:
        print(indent + "submission", ref)
        for job in by_submission.get(ref, ()):
            row = f' batch {job["batch"]} row {job["row"]}' if job["batch"] else ""
            print(indent + "  " + job["action"], job["job"] + row, "·", job["event"])
            if not job["results"]:
                print(indent + "    no matching receipt")
            for result in job["results"]:
                print(indent + "   ", result["status"], "·", result["event"])


def policy_text(policy):
    if "permissionMode" in policy:
        return f"permission mode {policy['permissionMode']} · sandbox and journal access unknown"
    access = {"not-needed": "no extra journal grant needed",
              "missing": "requested journal grant missing"}.get(policy["journalAccess"])
    return f"sandbox {policy['sandbox']} · " + (access or "journal grant " + policy["journalAccess"])


def describe_policy(turn, indent):
    if policy := turn.get("policy"):
        print(indent + policy_text(policy))


def describe_progress(turn, indent):
    if status := turn.get("streamStatus"):
        print(indent + "Claude stream", status.replace("-", " "), turn.get("captureFailure", ""))
    if detail := turn.get("progress"):
        print(indent + "provisional tool counts", detail["started"], "started", detail["finished"], "finished",
              "·", detail["results"], "results ·", detail["comparison"], detail["event"])


def describe_interruption(turn, indent):
    if stop := turn.get("interruption"):
        print(indent + "observation stopped at", stop["stage"], "· client identity unconfirmed", stop["event"])


def describe(reports):
    def show(value):
        return json.dumps(value, ensure_ascii=True) if isinstance(value, str) else value

    if not reports:
        print("No recorded client turns. Launch agent_client.py with itl run --events.")
    for report in reports:
        print("session", report["session"], report.get("client", "legacy"), report.get("purpose", "turn"),
              report.get("number", "unknown"), "invocation", report["invocation"] or "unconfirmed")
        if link := report.get("contribution"):
            print("  commit", link["commit"], "invocation assertion", link["assertion"], "ITL session", link["session"])
        if report.get("run") or report.get("phase"):
            print("  run", show(report.get("run")), "phase", show(report.get("phase")))
        if report.get("legBinding"):
            print("  controller binding", report["legBinding"])
        if report["selection"]:
            print("  selected", show(report.get("model", "unknown")), show(report.get("effort", "unknown")), report["selection"])
        if report.get("inputs"):
            print("  declared inputs", *report["inputs"])
        if report.get("resume"):
            print("  requested resume", show(report["resume"]))
        if report["supplied"]:
            print("  prompt supplied to process", report["supplied"])
        if report["thread"]:
            label = {"agy": "conversation", "claude": "session"}.get(report.get("client"), "thread")
            print("  bound", label, show(report["thread"]))
        if report.get("stream"):
            print("  observed stdout", report["stream"])
        describe_policy(report, "  ")
        describe_progress(report, "  ")
        describe_interruption(report, "  ")
        if report.get("interruption") and not report["binding"] and report["tools"]:
            print("  tools observed on the process only, no confirmed conversation")
        for tool in report["tools"]:
            state = tool.get("status") or ("finished" if tool["finish"] else "no recorded finish")
            if tool.get("exit") is not None:
                state += f' exit {tool["exit"]}'
            print(" ", tool["tool"], state, tool["start"] or "no recorded start", tool["finish"] or "")
        describe_plans(report, "  ")
        describe_submissions(report, "  ")
        result = report["result"]
        if result:
            status = f' · child exit {result["exit"]}' if "exit" in result else ""
            if "loopStatus" in result:
                status += f' · shell status {result["loopStatus"]}'
            for part in result.get("providerTurns", ()):
                print("  Claude turn from line", part["initLine"], "through", part["resultLine"] or "EOF", part["outcome"])
            print("  result", result["outcome"] + status, result["event"])
        else:
            print("  no recorded result")
        details = {c["event"]: c for c in report.get("captureDetails", ())}
        for ref in report["captures"]:
            if cut := details.get(ref):
                print("  declared capture", ref, "generation", cut["generation"],
                      cut["lines"], "lines", cut["bytes"], "bytes", "link", cut["link"])
            else:
                print("  sealed capture", ref)
