"""Interrupt turns of the stand-ins at every point that matters, and count what happened. Takes about ten seconds.

    python3 -m factory.clients.harness_rehearsal                 # all four clients that start turns here
    python3 -m factory.clients.harness_rehearsal --client codex --json

Run it before a change of the launcher and after it. Each case has a folder of its own that is removed afterwards, and a
host of its own that really dies. It exits 1 if a case went another way than it should. No live client can be reached
from here (harness_execution.py).
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import uuid

from factory.base import processes
from factory.clients import agent_client, harness_execution as execution, turn_ledger
from factory.clients.harness_execution import GRACE

CLIENTS = tuple(client for client in agent_client.ADAPTERS if "start" in execution.ABILITIES[client])
# Where the host dies, in the next turn of a conversation or in its first one.
CASES = {
    "before send, first turn": ("before-send", True), "before send": ("before-send", False),
    "about to start the client, first turn": ("marked", True), "about to start the client": ("marked", False),
    "client not noted, first turn": ("started", True), "client not noted": ("started", False),
    "delivered, no conversation named": ("delivered", True), "delivered": ("delivered", False),
    "the host alone dies": ("working", False),
    "settled, not acknowledged, first turn": ("settled", True), "settled, not acknowledged": ("settled", False),
    "settled, known to the worker alone": ("unreceipted", False),
    "settled, cut off after its tool": ("tool-passed-on", False), "settled, cut off after its words": ("words-passed-on", False),
}
# The launcher itself, killed between its mark of an open turn and the note of the client's process. Its first two arguments
# are the checkout and the step: just before it starts the client, or just after.
KILLED = """import os, signal, sys
root, step = sys.argv.pop(1), sys.argv.pop(1)
sys.path.insert(0, root)
from factory.clients import agent_client
known, start = agent_client.processes.identity, agent_client.subprocess.Popen
def identity(pid=None):
    return os.kill(os.getpid(), signal.SIGKILL) if pid and step == "started" else known(pid)
def popen(argv, *rest, **more):
    if step == "marked" and str(argv[0]).endswith("_standin.py"):
        os.kill(os.getpid(), signal.SIGKILL)
    return start(argv, *rest, **more)
agent_client.processes.identity, agent_client.subprocess.Popen = identity, popen
sys.exit(agent_client.main())"""
# Two launchers that start in the same moment: each looks at the session, and goes on only when the other has looked as well.
# The first two arguments are the checkout and the folder in which they tell each other.
TOGETHER = """import os, pathlib, sys, time
root, meeting = sys.argv.pop(1), pathlib.Path(sys.argv.pop(1))
sys.path.insert(0, root)
from factory.clients import agent_client
look = agent_client.settled
def settled(*args, **more):
    found = look(*args, **more)
    (meeting / str(os.getpid())).touch()
    limit = time.monotonic() + 20
    while len(list(meeting.iterdir())) < 2 and time.monotonic() < limit:
        time.sleep(0.005)
    return found
agent_client.settled = settled
sys.exit(agent_client.main())"""
PASSED_ON = {"unreceipted": 0, "tool-passed-on": 1, "words-passed-on": 2}  # how many of the worker's last three rows were written
# Turns that end badly while their host looks on: the stand-in's script, whether it is a first turn, and the outcome.
ENDINGS = {
    "fails": ("fail", False, "failed"), "stream breaks off": ("truncated", False, "failed"),
    "another conversation": ("mismatch", False, "mismatched"), "is stopped": ("hang", False, "cancelled"),
    "is stopped before a name": ("silent", True, "cancelled"), "is not signed in": ("not-logged-in", True, "signed-out"),
}
# A compaction whose launcher dies: just before it starts the server, just after, or alone while the server works. Only Codex has one.
COMPACTIONS = {"about to start a compaction": "marked", "compaction not noted": "started", "compaction goes on alone": "working"}
# Two commands in the same moment, and whether the session is new. The offline workers hold a lock for the whole turn instead.
AT_ONCE = {"two first turns at once": (("run", "run"), True), "two turns at once": (("run", "run"), False),
           "a turn and a compaction at once": (("run", "compact"), False), "two compactions at once": (("compact", "compact"), False)}
OFFLINE = agent_client.OFFLINE_CLIENTS
# The other clients have no such script, or no worker that keeps a record of its own.
ONLY = {"is not signed in": ("codex",), **dict.fromkeys(tuple(CASES)[-3:], OFFLINE),
        **dict.fromkeys(COMPACTIONS, ("codex",)),
        **{name: ("codex",) if "compact" in commands else CLIENTS[:2] for name, (commands, _) in AT_ONCE.items()},
        **{name: CLIENTS[:2] for name, (point, _) in CASES.items() if point in ("marked", "started")},
        **{name: CLIENTS[:2] for name in ("fails", "stream breaks off", "another conversation", "is stopped before a name")}}
# What one turn of a stand-in counts, and for how many turns each case has to come to. Codex counts by turns begun, so its
# next count holds a lost turn as well. agy adds nothing for a turn that it didn't finish.
UNIT = {"codex": dict(input=400, cache_read=600, cache_write=0, output=40, reasoning=7), "agy": dict(input=1200, cache_read=800, output=40, reasoning=10),
        **dict.fromkeys(OFFLINE, dict(input=4003, cache_read=0, cache_write=0, output=203, reasoning=0))}
TURNS = {"before send, first turn": (1, 1, 1), "before send": (2, 2, 2), "about to start the client, first turn": (1, 1),
         "about to start the client": (2, 2), "client not noted, first turn": (1, 1), "client not noted": (2, 2), "delivered, no conversation named": (1, 1, 0), "delivered": (3, 2, 1),
         "the host alone dies": (3, 2, 2), "settled, not acknowledged, first turn": (2, 2, 2), "settled, not acknowledged": (3, 3, 3),
         **dict.fromkeys(tuple(CASES)[-3:], (None, None, 3)), "fails": (3, 2), "stream breaks off": (3, 2), "another conversation": (2, 2),
         "is stopped": (3, 2, 2), "is stopped before a name": (1, 1), "is not signed in": (1,)}


def request(client):
    return ("fixture/local", "low") if client in OFFLINE else ("claude-opus-5-6", "high")


def tokens(client, name):
    """OpenCode also reports the one model call that a stopped turn had finished. Pi reports nothing for such a turn."""
    times = TURNS[name][min(CLIENTS.index(client), 2)]
    extra = dict(input=2001, output=101) if client == "opencode" and name in ("the host alone dies", "is stopped") else {}
    return {kind: times * count + extra.get(kind, 0) for kind, count in UNIT[client].items()} if times else {}


def until(done, seconds=30):
    limit = time.monotonic() + seconds
    while not done():
        if time.monotonic() > limit:
            raise TimeoutError("a rehearsal waited too long")
        time.sleep(0.02)


def die(client, base, session, thread, script, point):
    """Be the host of one turn and end at POINT, as if the machine had taken this process away."""
    rehearsal = execution.Rehearsal(client, Path(base), script)
    ask = (lambda: rehearsal.resume(session, thread, "Made-up, go on.", *request(client))) if thread else (
        lambda: rehearsal.start(session, "A made-up task.", *request(client)))
    if point == "before-send":
        execution.Attempt = lambda *args: os._exit(9)
    if point in ("marked", "started"):
        attempt = execution.Attempt
        execution.Attempt = lambda argv, *rest: attempt([argv[0], "-c", KILLED, str(execution.ROOT), point, *argv[2:]], *rest)
    before = rehearsal.launches()
    turn = ask()
    launcher, binding, kept = processes.identity(turn.process.pid), rehearsal.state / f"{session}.json", None
    if point == "unreceipted":
        reached(turn, lambda event: event.get("subtype") == "init")
        kept = binding.read_bytes()
    if point == "marked" or point == "settled" or point in PASSED_ON:
        turn.process.wait()
        turn._reader.join()
    elif script == "silent" or point == "started":
        until(lambda: rehearsal.launches() > before and (point == "started" or noted(rehearsal, session)))
    else:
        reached(turn, lambda event: event.get("type") == "assistant" if client in OFFLINE else event.get("subtype") == "init")
    # As if the launcher had gone just before it took the worker's receipt, or while it passed the answer on after that.
    if point in PASSED_ON:
        attempt = Path(json.loads(binding.read_text())["attempt"])
        rows = attempt.read_text().splitlines(keepends=True)
        first = next(i for i, row in enumerate(rows) if json.loads(row)["type"] == "user")
        attempt.write_text("".join(rows[:first + PASSED_ON[point]]))
    if kept:
        binding.write_bytes(kept)
    if point == "delivered":
        end_all(rehearsal, session, launcher)
    print(json.dumps([launcher, execution.summarize(turn.lines)]), flush=True)
    os._exit(9)


def reached(turn, wanted):
    if not turn.saw(wanted):
        raise TimeoutError("the turn never came to this point")


def marks_of(rehearsal, session):
    paths = (rehearsal.state / f"{session}.json", rehearsal.state / "attempts" / session / "first-turn.json")
    return [mark for path in paths if path.exists() and (mark := json.loads(path.read_text()).get("pending"))]


def noted(rehearsal, session):
    """Whether the launcher has written down its client's process. A client can be at work a moment before that."""
    return any(isinstance(mark.get("client"), dict) for mark in marks_of(rehearsal, session))


def end_all(rehearsal, session, launcher):
    """The launcher and its client, at once."""
    marks = marks_of(rehearsal, session)
    os.killpg(launcher["pid"], signal.SIGKILL)
    until(lambda: processes.gone(launcher) and all(processes.gone(mark["client"]) for mark in marks if mark.get("client")))


def look(rehearsal, session, attempt):
    """What a person does about a client that nobody noted: look, end it and say so. Until then the launcher itself refuses
    the next turn and the settling. Gives whether a client was in sight and whether all of that came out."""
    who, (model, effort), before = ("--client", rehearsal.client, "--session", session), request(rehearsal.client), rehearsal.launches()
    refused = [rehearsal._ask("run", *who, "--model", model, "--effort", effort, "Made-up, once more."), rehearsal._ask("reconcile", *who)]
    found = agent_client.in_sight(attempt)
    if found:
        refused.append(rehearsal._ask("reconcile", *who, "--no-client-runs"))
        end_seen(attempt)
    settled = rehearsal._ask("reconcile", *who, "--no-client-runs")
    return bool(found), all(one.returncode == 2 for one in refused) and settled.returncode == 0 and rehearsal.launches() == before


def end_seen(attempt):
    """The stand-in of ATTEMPT, whose launcher is gone."""
    if found := agent_client.in_sight(attempt):
        os.kill(found, signal.SIGKILL)
        until(lambda: agent_client.in_sight(attempt) is None)


def stop(launcher, number):
    """What is left of a turn's processes, if its launcher is still the same one."""
    if not processes.gone(launcher):
        os.killpg(launcher["pid"], number)


def end_badly(client, name):
    """A turn that its own host sees end, and the next one after it."""
    script, first, outcome = ENDINGS[name]
    offline = client in OFFLINE
    script = "hold" if offline and script == "hang" else script
    with tempfile.TemporaryDirectory() as folder, ExitStack() as cleanup:
        rehearsal, session, thread = execution.Rehearsal(client, Path(folder)), str(uuid.uuid4()), None
        (rehearsal.work / "CLAUDE.md").write_text("First line.\nLast line.\n")
        ask = request(client)
        if not first:
            thread = rehearsal.start(session, "A made-up task.", *ask).finish()["thread"]
        rehearsal.script = script if offline or first else f"ok,{script}"
        before = rehearsal.launches()
        turn = rehearsal.resume(session, thread, "Made-up, go on.", *ask) if thread else rehearsal.start(session, "A made-up task.", *ask)
        cleanup.callback(stop, processes.identity(turn.process.pid), signal.SIGKILL)
        if outcome == "cancelled":
            until(lambda: rehearsal.launches() > before and (offline or noted(rehearsal, session)))
            if not first:
                turn.saw(lambda event: event.get("type") == "assistant" if offline else event.get("subtype") == "init")
            ended = turn.cancel()
        else:
            ended = turn.finish()
        rehearsal.script = "ok"
        steps = [ended["outcome"], rehearsal.settle(session)["state"]]
        after = (rehearsal.resume(session, thread, "Another made-up task.", *ask) if thread else rehearsal.start(session, "Another made-up task.", *ask)).finish()
        report = rehearsal.history(session)
        row = dict(client=client, case=name, steps=steps, launches=rehearsal.launches(), outcomes=[a["outcome"] for a in report["attempts"]],
                   used=report["used"], tokens=report["used"]["tokens"], gaps=report["gaps"], ended=after["outcome"], same=thread in (None, after["thread"]))
        want = dict(tokens=tokens(client, name), steps=[outcome, "settled"], launches=3 - first, ended="answered", same=True, gaps=[],
                    outcomes=[*["answered"] * (not first), "failed" if outcome == "signed-out" else outcome, "answered"])
        return dict(row, want=want, good=row == {**row, **want})


def compact_alone(client, name):
    """A compaction that loses its launcher, and what may follow it in the same conversation."""
    point = COMPACTIONS[name]
    with tempfile.TemporaryDirectory() as folder, ExitStack() as cleanup:
        rehearsal, session = execution.Rehearsal(client, Path(folder)), str(uuid.uuid4())
        (rehearsal.work / "CLAUDE.md").write_text("First line.\nLast line.\n")
        model, effort = ask = request(client)
        thread, binding = rehearsal.start(session, "A made-up task.", *ask).finish()["thread"], rehearsal.state / f"{session}.json"
        before, who, started = json.loads(binding.read_text()), ("--client", client, "--session", session), rehearsal.launches()
        killed = ["-c", KILLED, str(execution.ROOT), point] if point != "working" else [str(execution.COMMAND)]
        host = subprocess.Popen([sys.executable, *killed, "compact", *who, "--cwd", str(rehearsal.work)], cwd=rehearsal.work, stdin=subprocess.DEVNULL,
                                env=rehearsal.env | {"CODEX_STANDIN_COMPACT": "hang"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        cleanup.callback(host.wait)
        cleanup.callback(host.kill)
        if point == "working":
            until((rehearsal.base / "codex-standin/hanging").exists)
            host.kill()
        host.wait(GRACE)
        mark = json.loads(binding.read_text())["pending"]
        cleanup.callback(end_seen, mark["compaction"])
        if point == "started":  # the server says so itself, a moment after its launcher has gone
            until(lambda: rehearsal.launches() > started)
        launched = rehearsal.launches()

        def refusals():
            """A turn, another compaction and the settling, each by the command of the loops."""
            return [rehearsal._ask(*args).returncode for args in (("run", *who, "--model", model, "--effort", effort, "Made-up."), ("compact", *who), ("reconcile", *who))]

        held = refusals() == [2] * 3 and rehearsal.inspect(session)["status"] == "unsettled"
        end_seen(mark["compaction"])
        if point != "working":  # the server has gone, and the mark can't say so
            held = held and refusals() == [2] * 3 and rehearsal._ask("reconcile", *who, "--no-client-runs").returncode == 0
        alone = rehearsal.launches() == launched
        after = rehearsal.resume(session, thread, "Another made-up task.", *ask).finish() if point != "working" else execution.summarize(
            rehearsal._ask("run", *who, "--model", model, "--effort", effort, "Another made-up task.").stdout.splitlines())
        now = json.loads(binding.read_text())
        row = dict(client=client, case=name, steps=["held" if held and alone else "not held", after["outcome"]], launches=rehearsal.launches(),
                   same=after["thread"] == thread, attempts=now["attempts"] - before["attempts"], marked=mark["client"] == agent_client.STARTING, left="pending" in now)
        want = dict(steps=["held", "answered"], launches=launched + 1, same=True, attempts=1, marked=point != "working", left=False)
        return dict(row, want=want, good=row == {**row, **want})


def at_once(client, name):
    """Two commands that start in the same moment in one session. One works, the other starts nothing and says so."""
    commands, first = AT_ONCE[name]
    with tempfile.TemporaryDirectory() as folder, ExitStack() as cleanup:
        rehearsal, session, thread = execution.Rehearsal(client, Path(folder)), str(uuid.uuid4()), None
        (rehearsal.work / "CLAUDE.md").write_text("First line.\nLast line.\n")
        meeting, binding = rehearsal.base / "meeting", rehearsal.state / f"{session}.json"
        meeting.mkdir()
        model, effort = ask = request(client)
        if not first:
            thread = rehearsal.start(session, "A made-up task.", *ask).finish()["thread"]
        rehearsal.script, launched = "hang,hang" if first else "ok,hang,hang", rehearsal.launches()
        who, more = ("--client", client, "--session", session, "--cwd", str(rehearsal.work)), {"run": ("--model", model, "--effort", effort, "Made-up, go on."), "compact": ()}
        both = [subprocess.Popen([sys.executable, "-c", TOGETHER, str(execution.ROOT), str(meeting), command, *who, *more[command]], cwd=rehearsal.work,
                                 env=rehearsal.env | {"CODEX_STANDIN_COMPACT": "hang"}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.PIPE, text=True, start_new_session=True) for command in commands]
        for launcher in both:
            cleanup.push(launcher)  # waits for it and closes its pipe
            cleanup.callback(launcher.kill)
        try:
            until(lambda: any(launcher.poll() is not None for launcher in both), GRACE)
        except TimeoutError:
            return dict(client=client, case=name, good=False, steps=[f"both went on, with {rehearsal.launches() - launched} clients"])
        lost = next(i for i, launcher in enumerate(both) if launcher.poll() is not None)
        said, won = both[lost].communicate()[1], both[1 - lost]
        until(lambda: rehearsal.launches() > launched and json.loads(binding.read_text() if binding.exists() else "{}").get("pending", {}).get("client") != agent_client.STARTING
              and binding.exists())  # its client works, and its conversation is known
        told = both[lost].returncode == 2 and "Nothing was started" in said
        mine = won.poll() is None and json.loads(binding.read_text())["pending"]["host"] == processes.identity(won.pid)
        started = rehearsal.launches() - launched
        won.terminate()
        won.communicate(timeout=GRACE)
        rehearsal.script, kept = "ok", json.loads(binding.read_text())
        after = rehearsal.resume(session, kept["thread"], "Another made-up task.", *ask).finish()
        row = dict(client=client, case=name, steps=["one refused" if told and mine else "not refused", after["outcome"]], launches=rehearsal.launches(),
                   started=started, same=after["thread"] == (thread or kept["thread"]), left="pending" in kept,
                   attempts=json.loads(binding.read_text())["attempts"])
        turns = (not first) + (commands[1 - lost] == "run") + 1
        want = dict(steps=["one refused", "answered"], launches=launched + 2, started=1, same=True, left=False, attempts=turns)
        return dict(row, want=want, good=row == {**row, **want})


def in_use(rehearsal, session):
    try:
        with rehearsal.ledger(session).claim():
            return False
    except turn_ledger.LedgerError:
        return True


def rehearse(client, name):
    try:
        return (_rehearse if name in CASES else compact_alone if name in COMPACTIONS else at_once if name in AT_ONCE else end_badly)(client, name)
    except (execution.HarnessError, OSError, ValueError, subprocess.SubprocessError) as exc:
        return dict(client=client, case=name, good=False, steps=[f"{type(exc).__name__}: {exc}"])


def _rehearse(client, name):
    """One case: an interrupted turn, what the next host may do, and the counts."""
    point, first = CASES[name]
    offline = client in OFFLINE
    with tempfile.TemporaryDirectory() as folder, ExitStack() as cleanup:
        rehearsal, session, thread = execution.Rehearsal(client, Path(folder)), str(uuid.uuid4()), None
        (rehearsal.work / "CLAUDE.md").write_text("First line.\nLast line.\n")
        ask = request(client)
        if not first:
            thread = rehearsal.start(session, "A made-up task.", *ask).finish()["thread"]
        good = rehearsal.endings()
        script = "silent" if point == "started" else ("hold" if offline else "silent" if first else "hang") if point in ("delivered", "working") else "ok"
        # The stand-ins of Codex and agy count their calls, and take the entry of that call.
        plan = script if offline or first else f"ok,{script}"
        host = subprocess.run([sys.executable, "-m", "factory.clients.harness_rehearsal", "--die", json.dumps([client, folder, session, thread, plan, point])],
                              cwd=execution.ROOT, env=dict(rehearsal.env), capture_output=True, text=True, timeout=60)
        launched, steps = rehearsal.launches(), []
        if host.returncode != 9:
            return dict(client=client, case=name, good=False, steps=[f"the host failed: {host.stderr[-400:]}"])
        launcher, told = json.loads(host.stdout) if host.stdout.strip() else (None, None)
        if launcher:
            cleanup.callback(stop, launcher, signal.SIGKILL)

        def refused(call):
            before = rehearsal.launches()
            try:
                call()
            except execution.HarnessError:
                return rehearsal.launches() == before
            return False

        again = lambda prompt, turn=None: (rehearsal.resume(session, thread, prompt, *ask, turn=turn) if thread
                                           else rehearsal.start(session, prompt, *ask, turn=turn))
        blocked = refused(lambda: again("Something else."))  # nothing follows before somebody has looked
        intent = rehearsal.ledger(session).open()
        facts = turn_ledger.evidence(rehearsal.state, session, intent)
        attempt = str(rehearsal.state / "attempts" / session / facts["attempt"]) if facts["attempt"] else None
        if point == "started":
            cleanup.callback(end_seen, attempt)
        found = rehearsal.settle(session)
        steps.append(found["state"])
        if found["state"] == "running" and launcher:  # the launcher and its client work on. Stop them as their host would have
            blocked = blocked and refused(lambda: rehearsal.recover(session))
            os.kill(launcher["pid"], signal.SIGTERM)
            until(lambda: not in_use(rehearsal, session))
            facts = turn_ledger.evidence(rehearsal.state, session, intent)
            found = rehearsal.settle(session)
            steps.append(found["state"])
        twice = rehearsal.settle(session)
        once = twice["again"] and {**twice, "again": False} == found if found["state"] in turn_ledger.CLOSED else twice == found
        answer = found["completion"]
        # What the dead host had heard is what the next one is given, without another launch.
        exact = rehearsal.launches() == launched and (not answer or not told or told["outcome"] == "incomplete" or (
            (answer["outcome"], answer["thread"], answer["reply"]) == (told["outcome"], told["thread"], told["reply"])
            and [answer["used"]["tokens"][kind] for kind in ("output", "cache_read")]
            == [told["usage"][kind] for kind in ("output_tokens", "cache_read_input_tokens")]))
        sent = "Made-up, go on." if thread else "A made-up task."
        if found["state"] == "unsent":
            steps.append("sent again")
            ended = again(sent, found["turn"]).finish()
        else:
            kept = refused(lambda: again(sent, intent["turn"]))  # one that was or may have been sent
            blocked = blocked and kept
            if found["state"] == "uncertain":
                try:
                    status = rehearsal.recover(session)
                    steps.append("given up" if rehearsal.settle(session)["state"] == "missed" else "recovered")
                    thread = status["thread"]
                except execution.HarnessError:
                    steps.append("held")
                    if point in ("marked", "started"):
                        seen, good_look = look(rehearsal, session, attempt)
                        blocked = blocked and good_look and seen == (point == "started")
                        steps.append("given up" if rehearsal.settle(session)["state"] == "missed" else "still held")
            elif found["completion"]:
                thread = found["completion"]["thread"] or thread
            ended = None if steps[-1] == "held" else again("Another made-up task.").finish()
        report = rehearsal.history(session)
        results = [a["outcome"] for a in report["attempts"]]
        # Every answered turn did the same work, so its tools and messages are counted alike, also in a recovered one.
        work = {json.dumps([a["messages"], [tool["outcome"] for tool in a["tools"]]]) for a in report["attempts"] if a["outcome"] == "answered"}
        row = dict(client=client, case=name, steps=steps, launched=launched, launches=rehearsal.launches(), turns=len({a["turn"] for a in report["attempts"]}),
                   outcomes=results, used=report["used"], tokens=report["used"]["tokens"], complete=report["used"]["complete"],
                   endings=rehearsal.endings() - good, gaps=report["gaps"], blocked=blocked, once=once, exact=exact, alike=len(work) < 2,
                   ended=ended and ended["outcome"], same=ended is None or thread is None or ended["thread"] == thread, facts=facts)
        want = expected(client, name)
        return dict(row, want=want, good=row == {**row, **want})


def expected(client, name):
    """What has to come out of a case. `launches` counts every start of a client, also the good turns around the interrupted one.
    `endings` counts the closing results from the interrupted one on, in what the clients themselves streamed."""
    point, first = CASES[name]
    offline, before = client in OFFLINE, 0 if first else 1
    good = ["answered"] * before
    common = dict(blocked=True, once=True, exact=True, alike=True, same=True, gaps=[], ended="answered", tokens=tokens(client, name), endings=1, complete=True)
    if point == "before-send":
        return dict(common, steps=["unsent", "sent again"], launched=before, launches=before + 1, turns=before + 1,
                    outcomes=[*good, "not-started", "answered"])
    if point in ("marked", "started"):
        launched = before + (point == "started")
        return dict(common, complete=not first, steps=["uncertain", "held", "given up"], launched=launched, launches=launched + 1, turns=before + 2,
                    outcomes=[*good, "unknown", "answered"])
    if point == "settled" or point in PASSED_ON:
        return dict(common, endings=2 if point == "settled" else 1, steps=["settled"], launched=before + 1, launches=before + 2, turns=before + 2, outcomes=[*good, "answered", "answered"])
    if point == "working":
        # Only an offline worker gives a stopped turn a closing result. Pi has no count for it.
        return dict(common, endings=2 if offline else 1, complete=client != "pi", steps=["running", "settled"], launched=before + 1, launches=before + 2, turns=before + 2, outcomes=[*good, "cancelled", "answered"])
    if offline:  # only its worker could say what became of it, and that one is gone
        return dict(common, endings=0, complete=False, steps=["uncertain", "held"], launched=before + 1, launches=before + 1, turns=before + 1, outcomes=[*good, None], ended=None)
    return dict(common, complete=not first, steps=["uncertain", "given up"], launched=before + 1, launches=before + 2, turns=before + 2,
                outcomes=[*good, "unknown", "answered"])


def describe(row):
    used = row.get("used")
    tokens = " · ".join(f"{n} {k.replace('_', ' ')}" for k, n in used["tokens"].items()) if used else ""
    return (f"{'ok  ' if row['good'] else 'WRONG'} {row['client']:<9}{row['case']:<39}{' → '.join(row['steps'])}"
            + (f" · {row['launches']} launches, {sum(o not in ('not-started', 'unknown', None) for o in row['outcomes'])} ends · "
               f"{'' if used['complete'] else 'at least '}{tokens or 'no tokens'}" if used else ""))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m factory.clients.harness_rehearsal",
                                 description="Interrupt turns of the stand-ins and count launches, endings and tokens. No live client.")
    ap.add_argument("--client", choices=CLIENTS, action="append", help="can be repeated. Without it all of them")
    ap.add_argument("--json", action="store_true", help="print each case with the facts that were found")
    ap.add_argument("--die", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.die:
        die(*json.loads(a.die))
    chosen = a.client or CLIENTS
    pairs = [(client, name) for client in chosen for name in (*CASES, *ENDINGS, *COMPACTIONS, *AT_ONCE)
             if client in ONLY.get(name, CLIENTS)]
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(lambda pair: rehearse(*pair), pairs))
    print(json.dumps(rows, indent=1) if a.json else "\n".join(map(describe, rows)))
    return int(not all(row["good"] for row in rows))


if __name__ == "__main__":
    sys.exit(main())
