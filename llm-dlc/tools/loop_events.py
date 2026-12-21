"""Optional loop observations. No provider text, transcripts, verdict reasons or task arguments."""
import math
import os
from pathlib import Path
import re
import stat
import sys

from client_events import Events, event, factory_launch, identity, now

SOURCE = "feature-loop"
MODES = ("cycle", "summary", "compact")
DECISIONS = ("stop", "continue", "withdrawn", "timeout-stop", "timeout-continue", "rule-stop")


def _id(value):
    return isinstance(value, str) and bool(re.fullmatch("[a-f0-9]{32}", value))


def _count(value):
    return value if type(value) is int and 0 <= value < 2**63 else None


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
                with self.path.open() as source:
                    ids = source.read(160).split()
                if len(ids) != 4 or not all(map(_id, ids)):
                    raise ValueError("missing turn marker")
                self.launch = ids
            _, invocation, binding, subject = self.launch
            key = invocation + "/" + suffix
            inputs = [invocation, binding, subject] + ([parent] if parent else [])
            factory_launch.destination(".", self.cli).append([
                event(SOURCE, key, kind, data, inputs=inputs, occurred=now())])
            return identity(SOURCE, key)
        except Exception:
            self.disabled = True
            print("ITL compaction history gap", file=sys.stderr)
            return None

    def boundary(self, meta):
        self.count += 1
        trigger = meta.get("trigger", "auto")
        return self._append(str(self.count), "ContextCompacted",
                            dict(trigger=trigger if trigger in ("manual", "auto") else "unknown", **tokens(meta)))

    def question(self, boundary, number):
        if boundary:
            return self._append(boundary + "/question", "CompactionDecisionRequested",
                                dict(question=_count(number), commitSince=False), boundary)

    def decision(self, question, verdict):
        if question and verdict in DECISIONS:
            self._append(question + "/decision", "CompactionDecision", dict(decision=verdict), question)

    def result(self, result, cost):
        if not self.manual:
            return
        self.results += 1
        outcome = result.get("subtype")
        status = "failed" if result.get("is_error") or (isinstance(outcome, str) and outcome.startswith("error")) else (
            "completed" if outcome == "success" else "unknown")
        amount = (cost or {}).get("turnUsd")
        if type(amount) not in (float, int) or not 0 <= amount <= 1e12 or not math.isfinite(amount):
            amount = None
        self._append("result/" + str(self.results), "CompactionResult",
                     dict(outcome=status, turnUsd=amount, boundaries=self.count))

    def close(self):
        if self.manual and not self.results:
            self.result({}, None)



def attach(rows, legs, turns, on_gap):
    """Resolve only explicit references within this leg and invocation, in journal order."""
    subjects = {turn["selection"]: turn for turn in turns if turn.get("legBinding")}
    parents = {}
    for row in rows:
        if row["source"] != SOURCE or row["version"] != 1:
            continue
        try:
            inv, binding, *refs = row["inputs"]
            data, kind, ref = row["data"], row["kind"], row["id"]
            leg = legs[binding]
            if not _id(inv) or ref != identity(SOURCE, row["key"]):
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
                                     client=data["client"], cycle=data["cycle"])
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
            elif kind == "CompactionResult":
                usd = data["turnUsd"]
                if (links or turn["purpose"] != "compact" or not re.fullmatch(inv + "/result/[1-9][0-9]*", row["key"])
                        or data["outcome"] not in ("completed", "failed", "unknown")
                        or usd is not None and (type(usd) not in (float, int) or not 0 <= usd <= 1e12)):
                    raise ValueError
                parents[subject]["results"].append(dict(event=ref, outcome=data["outcome"], turnUsd=usd))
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
                raise ValueError("unbound compaction observation") from None
            on_gap(row)
