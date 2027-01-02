"""Optional loop observations. No provider text, transcripts, verdict reasons or task arguments."""
import math
import os
from pathlib import Path
import re
import stat
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "llm-dlc/tools"))

from client_events import CLAUDE, Events, event, factory_launch, identity, now

SOURCE = "feature-loop"
MODES = ("cycle", "summary", "compact")
DECISIONS = ("stop", "continue", "withdrawn", "timeout-stop", "timeout-continue", "rule-stop")


def _id(value):
    return isinstance(value, str) and bool(re.fullmatch("[a-f0-9]{32}", value))


def _count(value):
    return value if type(value) is int and 0 <= value < 2**63 else None


def _usd(value):
    return value if type(value) in (float, int) and 0 <= value <= 1e12 and math.isfinite(value) else None


def context(env, invocation):
    session = env.get("ITL_EVENT_SESSION")
    if not _id(session) or not _id(invocation):
        return {}
    kind = env.get("ITL_EVENT_LOOP_KIND")
    cycle = env.get("ITL_EVENT_LOOP_CYCLE", "")
    if kind in MODES and re.fullmatch("[0-9]{1,9}", cycle):
        return dict(itlSession=session, cycle=int(cycle), purpose=kind)
    return {}


def notify(env, history, invocation, binding, client, selection=None):
    """Hand off a checked occurrence to the progress reader before provider dispatch."""
    data = context(env, invocation)
    if not data or not _id(binding):
        return
    path = Path(env["ITL_EVENT_LOOP_MARKER"])
    if not path.is_absolute() or not path.name.startswith("feature-loop-observation."):
        raise ValueError("expected loop-owned marker")
    if data["purpose"] == "compact":
        inputs = [invocation, binding] + ([selection] if selection else [])
        history.append([event(SOURCE, invocation, "CompactionRequested", dict(**data, client=client),
                              inputs=inputs, occurred=now())])
        selection = identity(SOURCE, invocation)
    if not _id(selection):
        raise ValueError("unbound loop observation")
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "w") as marker:
        info = os.fstat(marker.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1
                or info.st_size or info.st_mode & 0o077):
            raise ValueError("expected private empty marker")
        print(data["itlSession"], invocation, binding, selection, file=marker)


def manual(cwd, session, client):
    """Codex and agy compact a bound thread via RPC. No prompt or client selection is implied."""
    from client_events import active_leg
    history, invocation = Events.launched(cwd, timeout=factory_launch.OBSERVER_TIMEOUT)
    binding = os.environ["ITL_EVENT_LEG"]
    active_leg(history, binding, session)
    notify(os.environ, history, invocation, binding, client)


def tokens(meta):
    return dict(before=_count(meta.get("pre_tokens", meta.get("preTokens"))),
                after=_count(meta.get("post_tokens", meta.get("postTokens"))),
                reportedInput=_count(meta.get("reported_input_tokens")))


def _marker(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)) as source:
        info = os.fstat(source.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1
                or info.st_size > 160 or info.st_mode & 0o077):
            raise ValueError("expected private turn marker")
        ids = source.read(161).split()
    if len(ids) != 4 or not all(map(_id, ids)):
        raise ValueError("missing turn marker")
    return ids


class ClaudeProgress:
    """One writer, one pending count snapshot. Never put provider bytes on the queue."""

    # Allow the foreground recorder to close its pipe after the final append.
    # EOF always wakes the writer immediately, including on an empty turn.
    RESULT_COALESCE = 0.060

    def __init__(self, path, cli, manual):
        import threading
        self.path, self.cli, self.manual = path, cli, manual
        self.changed = threading.Condition()
        self.thread = None
        self.started = self.finished = self.results = 0
        self.flush_at = None
        self.closed = self.eof = self.failed = False

    def see(self, row):
        if self.failed or not isinstance(row, dict) or row.get("parent_tool_use_id") is not None:
            return
        kind = row.get("type")
        result = kind == "result"
        compact = kind == "system" and row.get("subtype") == "compact_boundary"
        boundary = result or compact
        count = 0
        if kind in ("assistant", "user") and isinstance(row.get("message"), dict):
            blocks = row["message"].get("content")
            if isinstance(blocks, list):
                name = "tool_use" if kind == "assistant" else "tool_result"
                count = sum(isinstance(block, dict) and block.get("type") == name for block in blocks)
        if not count and not boundary:
            return
        if self.thread is None:
            import threading
            self.thread = threading.Thread(target=self._send, daemon=True, name="claude-progress")
            try:
                self.thread.start()
            except RuntimeError:
                self.thread = None
                self.failed = True
                return
        with self.changed:
            if kind == "assistant":
                self.started += count
            elif kind == "user":
                self.finished += count
            elif result:
                self.results += 1
            if compact:
                self.flush_at = 0.0
            elif result:
                import time
                target = time.monotonic() + self.RESULT_COALESCE
                self.flush_at = target if self.flush_at is None else min(self.flush_at, target)
            self.changed.notify()

    def _send(self):
        import time
        try:
            _, invocation, binding, subject = _marker(self.path)
            selection = identity(CLAUDE, invocation + "/selection")
            if subject != (identity(SOURCE, invocation) if self.manual else selection):
                raise ValueError("different Claude selection")
            history = factory_launch.destination(".", self.cli)
            ordinal, due, prior = 0, 0, (0, 0, 0)
            while True:
                with self.changed:
                    counts = self.started, self.finished, self.results
                    if not self.closed:
                        if self.flush_at is None:
                            if prior == counts:
                                self.changed.wait()
                                continue
                            remaining = due - time.monotonic()
                        else:
                            remaining = self.flush_at - time.monotonic()
                        if remaining > 0:
                            self.changed.wait(remaining)
                            continue
                    closed, eof = self.closed, self.eof
                    self.flush_at = None
                # Cap even a hostile stream of apparent boundaries. Reserve the final totals.
                if (ordinal < 512 and prior != counts) or eof:
                    ordinal += 1
                    data = dict(attempt=invocation, ordinal=ordinal, started=counts[0], finished=counts[1],
                                results=counts[2], eof=eof)
                    history.append([event(CLAUDE, f"{invocation}/progress/{ordinal}", "TurnProgress", data,
                                          inputs=[selection, invocation, binding], occurred=now())])
                    due = time.monotonic() + 15
                prior = counts
                if closed:
                    return
        except Exception:
            # A timeout leaves the append uncertain. Stop just this optional observer.
            self.failed = True

    def close(self, eof):
        if self.thread:
            with self.changed:
                self.closed, self.eof = True, eof
                self.changed.notify()
            self.thread.join(0.25)
        if self.failed or self.thread and self.thread.is_alive():
            print("ITL provisional progress unavailable", file=sys.stderr)


class Progress:
    """One foreground stream. Each boundary has its own question and optional answer."""

    def __init__(self, path, cli, manual):
        self.path, self.cli, self.manual = Path(path), cli, manual
        self.count = 0
        self.results = 0
        self.disabled = False
        self.launch = None

    def _append(self, suffix, kind, data, parent=None):
        if self.disabled:
            return None
        try:
            if not self.launch:
                self.launch = _marker(self.path)
            _, invocation, binding, subject = self.launch
            key = invocation + "/" + suffix
            inputs = [invocation, binding, subject] + ([parent] if parent else [])
            factory_launch.destination(".", self.cli).append([
                event(SOURCE, key, kind, data, inputs=inputs, occurred=now())])
            return identity(SOURCE, key)
        except Exception:
            self.disabled = True
            print("ITL loop history gap", file=sys.stderr)
            return None

    def boundary(self, meta):
        self.count += 1
        trigger = meta.get("trigger", "auto")
        return self._append(str(self.count), "ContextCompacted",
                            dict(trigger=trigger if trigger in ("manual", "auto") else "unknown", **tokens(meta)))

    def question(self, boundary, number, commit_since=False):  # a loop from before 2026-12-25 asked only without a commit
        if boundary:
            return self._append(boundary + "/question", "CompactionDecisionRequested",
                                dict(question=_count(number), commitSince=commit_since), boundary)

    def decision(self, question, verdict):
        if question and verdict in DECISIONS:
            self._append(question + "/decision", "CompactionDecision", dict(decision=verdict), question)

    def result(self, result, cost):
        if result.get("parent_tool_use_id"):
            return
        self.results += 1
        outcome = result.get("subtype")
        status = "failed" if result.get("is_error") or (isinstance(outcome, str) and outcome.startswith("error")) else (
            "completed" if outcome == "success" else "unknown")
        # A provider total can include earlier turns. Only the accounting
        # reader knows when it has isolated this result's contribution.
        self._append("result/" + str(self.results), "CompactionResult" if self.manual else "LoopTurnResult",
                     dict(outcome=status, turnUsd=_usd((cost or {}).get("turnUsd")), boundaries=self.count,
                          steps=_count(result.get("num_turns")), durationMs=_count(result.get("duration_ms"))))

    def close(self):
        if self.manual and not self.results:
            self.result({}, None)


def _question(directory, session, cycle, turn):
    """The loop's private per-process turn path distinguishes resumed legs."""
    from factory.briefs import conductor
    matches = [e["n"] for e in conductor.read_events(directory)
               if e.get("type") == "run" and e.get("needsVerdict") and e.get("turn") == turn
               and e.get("cycle") == cycle and e.get("session") == session]
    number, = matches
    if not _count(number):
        raise ValueError("invalid conductor reference")
    return number


def check_decision(cycle, basis, decision, committed):
    if (not _count(cycle) or type(committed) is not bool
            or basis not in ("watcher", "timeout", "count", "unavailable", "asked")
            or decision not in {"count": ("not-asked",), "asked": ("stop",)}.get(basis, ("stop", "continue"))):
        raise ValueError("invalid cycle decision")


def cycle_decision(history, binding, session, cycle, directory, turn, invocation, selection, decision, basis, committed):
    """Capture the decision the loop consumed. A late verdict cannot change it."""
    if not all(map(_id, (binding, invocation, selection))):
        raise ValueError("invalid cycle inputs")
    check_decision(cycle, basis, decision, committed)
    if basis in ("watcher", "timeout") and directory is None:
        raise ValueError("missing conductor directory")
    number = _question(directory, session, cycle, turn) if basis in ("watcher", "timeout") else None
    data = dict(cycle=cycle, decision=decision, basis=basis, question=number, committed=committed)
    history.append([event(SOURCE, invocation + "/decision", "CycleDecision", data,
                          inputs=[invocation, binding, selection], occurred=now())])


def check_compaction(cycle, client, outcome):
    if (_count(cycle) is None or client not in ("agy", "codex", "claude")
            or outcome not in ("completed", "failed", "skipped-auto", "skipped-fresh")
            or (outcome == "skipped-auto" and client != "agy") or (outcome == "skipped-fresh" and cycle)):
        raise ValueError("invalid compaction policy")


def compaction_policy(history, binding, session, cycle, client, outcome):
    """A skipped operation has no invocation. Bind the policy directly to its controller."""
    if not _id(binding):
        raise ValueError("invalid controller binding")
    check_compaction(cycle, client, outcome)
    from client_events import active_leg
    active_leg(history, binding, session)
    data = dict(cycle=cycle, client=client, requested="compact-after" if cycle else "compact-first",
                outcome=outcome, when="end-of-cycle" if cycle else "before-first-cycle")
    history.append([event(SOURCE, f"{binding}/compact/{cycle}", "CompactionPolicy", data,
                          inputs=[binding], occurred=now())])


def _observe(operation, session, cycle, *args):
    cli, binding = os.environ["FEATURE_LOOP_EVENT_CLI"], os.environ["FEATURE_LOOP_EVENT_BINDING"]
    history = factory_launch.destination(".", cli)
    if operation == "compact":
        compaction_policy(history, binding, session, int(cycle), *args)
    elif operation == "decision":
        turn, inv, selection, decision, basis, committed = args
        if committed not in ("yes", "no"):
            raise ValueError("invalid commit flag")
        conductor_dir = os.environ.get("LOOP_CONDUCTOR")
        cycle_decision(history, binding, session, int(cycle), Path(conductor_dir) if conductor_dir else None,
                       turn, inv, selection, decision, basis, committed == "yes")
    else:
        raise ValueError("unknown observation")


def _policy(row, leg):
    data = row["data"]
    cycle, outcome, client = data["cycle"], data["outcome"], data["client"]
    check_compaction(cycle, client, outcome)
    if (row["key"] != f'{row["inputs"][0]}/compact/{cycle}'
            or data["when"] != ("end-of-cycle" if cycle else "before-first-cycle")
            or data["requested"] != ("compact-after" if cycle else "compact-first")):
        raise ValueError
    leg.setdefault("compactionPolicy", []).append(dict(event=row["id"], cycle=cycle, client=client,
        requested=data["requested"], outcome=outcome, when=data["when"]))


def _cycle(row, leg, turn):
    data = row["data"]
    decision, basis, question = data["decision"], data["basis"], data["question"]
    check_decision(data["cycle"], basis, decision, data["committed"])
    if (turn["purpose"] != "cycle" or data["cycle"] != _count(turn["cycle"])
            or row["key"] != turn["invocation"] + "/decision"
            or (not _count(question) if basis in ("watcher", "timeout") else question is not None)):
        raise ValueError
    leg.setdefault("cycleDecisions", []).append(dict(event=row["id"], invocation=turn["invocation"],
        selection=turn["selection"], cycle=data["cycle"], decision=decision,
        basis=basis, committed=data["committed"], question=question))


def _result(row, leg, turn, manual):
    inv = turn["invocation"]
    data = row["data"]
    if (row["kind"] != ("CompactionResult" if manual else "LoopTurnResult")
            or _count(turn["cycle"]) is None or turn["purpose"] not in MODES
            or (turn["purpose"] == "compact") != bool(manual)
            or not re.fullmatch(inv + "/result/[1-9][0-9]{0,8}", row["key"])
            or data["outcome"] not in ("completed", "failed", "unknown")
            or (data["turnUsd"] is not None and _usd(data["turnUsd"]) is None)
            or any(data.get(k) is not None and _count(data[k]) is None for k in ("steps", "durationMs"))):
        raise ValueError
    item = dict(event=row["id"], outcome=data["outcome"], turnUsd=data["turnUsd"])
    leg.setdefault("results", []).append(dict(**item, invocation=inv, purpose=turn["purpose"],
        cycle=turn["cycle"], selection=turn.get("selection"), ordinal=int(row["key"].split("/")[-1]),
        steps=data.get("steps"), durationMs=data.get("durationMs")))
    if manual:
        manual["results"].append(item)


def attach(rows, legs, turns, on_gap):
    """Resolve only explicit references within this leg and invocation, in journal order."""
    subjects = {turn["selection"]: turn for turn in turns if turn.get("legBinding")}
    parents = {}
    for row in rows:
        if row["source"] != SOURCE or row["version"] != 1:
            continue
        try:
            data, kind, ref = row["data"], row["kind"], row["id"]
            if ref != identity(SOURCE, row["key"]):
                raise ValueError
            if kind == "CompactionPolicy":
                binding, = row["inputs"]
                _policy(row, legs[binding])
                continue
            inv, binding, *refs = row["inputs"]
            leg = legs[binding]
            if not _id(inv):
                raise ValueError
            if kind == "CompactionRequested":
                if (row["key"] != inv or data["purpose"] != "compact" or not _id(data["itlSession"])
                        or _count(data["cycle"]) is None or data["client"] not in ("codex", "agy", "claude")):
                    raise ValueError
                if data["client"] == "claude":
                    selection, = refs
                    target = subjects[selection]
                    if (target["legBinding"] != binding or target["invocation"] != inv
                            or any(target[k] != data[k] for k in ("purpose", "cycle", "itlSession", "client"))):
                        raise ValueError
                elif refs:
                    raise ValueError
                subjects[ref] = dict(invocation=inv, legBinding=binding, purpose="compact", itlSession=data["itlSession"],
                                     client=data["client"], cycle=data["cycle"], selection=refs[0] if refs else None)
                item = dict(event=ref, invocation=inv, client=data["client"], cycle=data["cycle"],
                            itlSession=data["itlSession"], manual=True, boundaries=[], results=[])
                leg.setdefault("compactions", []).append(item)
                parents[ref] = item
                continue
            subject, *links = refs
            turn = subjects[subject]
            if turn["legBinding"] != binding or turn["invocation"] != inv:
                raise ValueError
            if kind == "ContextCompacted":
                if (links or not re.fullmatch(inv + "/[1-9][0-9]*", row["key"])
                        or data["trigger"] not in ("auto", "manual", "unknown")):
                    raise ValueError
                item = dict(event=ref, invocation=inv, client=turn["client"], cycle=turn["cycle"],
                            itlSession=turn["itlSession"], trigger=data["trigger"],
                            **{k: _count(data[k]) for k in ("before", "after", "reportedInput")})
                if turn["purpose"] == "compact":
                    parents[subject]["boundaries"].append(item)
                else:
                    leg.setdefault("compactions", []).append(item)
                parents[ref] = item
            elif kind in ("CompactionResult", "LoopTurnResult", "CycleDecision"):
                if links:
                    raise ValueError
                if kind == "CycleDecision":
                    _cycle(row, leg, turn)
                else:
                    _result(row, leg, turn, parents.get(subject))
            else:
                parent, = links
                item = parents[parent]
                if item["invocation"] != inv or item.get("manual") or "decision" in item:
                    raise ValueError
                if kind == "CompactionDecisionRequested" and row["key"] == inv + "/" + parent + "/question" and item["event"] == parent:
                    item.update(question=ref, number=_count(data["question"]))
                    parents[ref] = item
                elif (kind == "CompactionDecision" and row["key"] == inv + "/" + parent + "/decision"
                      and parent == item.get("question", item["event"]) and data["decision"] in DECISIONS):
                    item.update(decision=data["decision"], verdict=ref)
                else:
                    raise ValueError
        except (ValueError, TypeError, KeyError, IndexError):
            if on_gap is None:
                raise ValueError("unbound loop observation") from None
            on_gap(row)


if __name__ == "__main__":
    try:
        _observe(*sys.argv[1:])
    except Exception:
        sys.exit("ITL loop history gap")
