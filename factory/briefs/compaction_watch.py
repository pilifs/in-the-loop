"""The watch over a turn that compacts: each time, the run's watcher is asked whether the turn goes on.

A turn can compact many times and go on for days, so every compaction of its own asks, after a commit too. The turn goes
on while the watcher judges, and silence leaves it running. One question is open at a time: a compaction meanwhile asks
nothing, and the next question covers both. Before it asks, the scratch is copied (scratch_copy.py), and the question says
whether newer work lies there. `stop` reaches the agent itself, which then ends the turn (conductor.py, STOPPING). Where the
client takes no such text, the turn is ended from here.

The display of a turn (loop-common.sh) tells a `Watch` of each compaction and of the turn's end. When to ask (`asks`), what to
ask (`question`) and what an answer does (`follows`) are plain functions. replays/compactions puts the compactions of past
runs to them.
"""
from __future__ import annotations

import os
from pathlib import Path
import signal
import threading
import time

from factory.briefs import conductor, scratch_copy, scratch_newer


LOOK = 1  # seconds between two looks for an answer


def asks(trigger: str, waiting: bool) -> bool:
    """Whether a compaction asks. The loop's own compaction between two cycles never does."""
    return trigger != "manual" and not waiting


def question(commit: dict | None, seen: str, first: bool, elapsed: int, calls: int, now: float, newer: list | None = None) -> dict:
    """What the event says. COMMIT is the last one of the run's workspace, None if it couldn't be read, and SEEN the one
    at the question before, or at the start of the cycle if this is the FIRST. NEWER is the work that is only in scratch."""
    import run_common
    made = None if commit is None else commit["change"] != seen
    since, old = "the cycle began" if first else "the last question", commit and run_common.span(now - commit["at"])
    commits = ("The last commit couldn't be read." if commit is None else
               f"It has committed since {since}, last {old} ago." if made else
               f"No commit since {since}. The last one is {old} old.")
    return {"commitSince": made, "since": seen, "lastCommit": commit, "elapsedSeconds": elapsed, "topLevelToolCalls": calls,
            "question": f"The session compacted during the cycle, {run_common.span(elapsed)} into its turn and after {calls} tool "
                        f"calls of its own. {commits} {scratch_newer.words(newer, now) + ' ' if newer else ''}Is the work moving, or is "
                        f"the session stuck?"}


def follows(verdict: str | None, over: bool, takes_stop: bool) -> str:
    """What comes of a question: the turn `goes on`, the agent is `told` to end it, it is `ended` from here, or the
    question is `withdrawn` because the turn was over first."""
    if verdict == "stop":
        return "told" if takes_stop else "ended"
    return "withdrawn" if over and verdict is None else "goes on"


def settlement(verdict: str | None, over: bool, takes_stop: bool) -> dict:
    """What the final locked observation means for the turn and its history."""
    outcome = follows(verdict, over, takes_stop)
    return {"outcome": outcome, "record": verdict or ("withdrawn" if outcome == "withdrawn" else "timeout-continue")}


def tree(pid: int) -> list[int]:
    """The process and its descendants, so that a test run it started doesn't outlive the turn."""
    found = [pid]
    try:
        for task in Path(f"/proc/{pid}/task").iterdir():
            for child in (task / "children").read_text().split():
                found += tree(int(child))
    except OSError:
        pass
    return found


class Watch:
    """One turn of a run. SAY writes to its log. HISTORY, if given, records each question and answer (loop_events.py)."""

    def __init__(self, directory, seen: str, say, history=None, environ=os.environ):
        self.directory, self.seen, self.say, self.history, self.environ = Path(directory), seen, say, history, environ
        self.patience = int(environ.get("FEATURE_LOOP_CONDUCTOR_WAIT") or 900)
        self.takes_stop = environ.get("LOOP_WATCH_STOP") == "yes"
        self.began, self.first, self.over, self.waiter = time.monotonic(), True, threading.Event(), None

    def compacted(self, trigger: str, tokens: int | None, at: str, calls: int, boundary=None) -> None:
        if trigger == "manual":
            return
        elapsed = int(time.monotonic() - self.began)
        asking = asks(trigger, self.waiter is not None and self.waiter.is_alive())
        thread = threading.Thread(target=self._look, args=(asking, tokens, at, calls, elapsed, boundary), daemon=True)
        if asking:
            self.waiter = thread
        thread.start()

    def _look(self, asking: bool, *compaction) -> None:
        """Beside the turn, whose display goes on meanwhile."""
        try:
            if line := scratch_copy.now(self.directory, "a compaction"):
                self.say(line)
            if asking and not self.over.is_set():
                self._ask(*compaction)
        except Exception as err:
            self.say(f"the conductor could not be asked ({err})")

    def _ask(self, tokens: int | None, at: str, calls: int, elapsed: int, boundary) -> None:
        commit = scratch_newer.last_commit()
        said = question(commit, self.seen, self.first, elapsed, calls, time.time(), scratch_copy.newer(self.directory))
        event = conductor.append_event(
            self.directory, type="compaction", needsVerdict=True, tokens=tokens, takesStop=self.takes_stop,
            compactFirst=self.environ.get("LOOP_WATCH_HANDOVER") or "unknown", cycle=self.environ.get("LOOP_WATCH_CYCLE"),
            session=self.environ.get("LOOP_WATCH_SESSION"), transcript=self.environ.get("LOOP_WATCH_TRANSCRIPT"),
            deadline=time.time() + self.patience, **said)
        self.seen, self.first = commit["change"] if commit else self.seen, False
        what = {True: "compacted after a commit", False: "compacted with no commit", None: "compacted"}[said["commitSince"]] + at
        self.say(f"{what}: asking the conductor (event {event['n']}), for up to {self.patience} s")
        self._settle(event, what, self.history.question(boundary, event["n"], said["commitSince"]) if self.history else None)

    def _settle(self, event: dict, what: str, asked) -> None:
        verdict = conductor.read_verdict(self.directory, event["n"])
        while verdict is None and time.time() < event["deadline"] and not self.over.is_set():
            self.over.wait(LOOK)
            verdict = conductor.read_verdict(self.directory, event["n"])
        with conductor.command_lock(self.directory):  # as every answer: one either came before this last look or is refused
            verdict, over = conductor.read_verdict(self.directory, event["n"], event["deadline"]), self.over.is_set()
            word, reason = (verdict or {}).get("verdict"), (verdict or {}).get("reason")
            result = settlement(word, over, self.takes_stop)
            if result["outcome"] == "withdrawn":
                conductor.append_event(self.directory, type="withdrawn", event=event["n"],
                                       note="the turn ended by itself before a verdict came: nothing to judge")
        if self.history:
            self.history.decision(asked, result["record"])
        outcome = result["outcome"]
        if outcome == "withdrawn":
            self.say(f"the turn ended before the conductor answered event {event['n']}")
        elif outcome == "ended":
            self._end(f"{what}, and the conductor said stop: {reason}", over)
        elif outcome == "told":
            self.say(f"the conductor says stop: {reason}")
            self._keep(f"{what}, and the conductor said stop: {reason}")
        elif word:
            self.say(f"the conductor says continue: {reason}")
            self._keep(f"{what}; the conductor let the turn go on: {reason}")
        else:
            self.say(f"no verdict from the conductor in {self.patience} s: the turn goes on, as in a loop without one")
            self._keep(f"{what}; no verdict came from the conductor in {self.patience} s, and the turn went on")

    def _keep(self, text: str) -> None:
        """For the run's record, under the line of the cycle once it has one."""
        with open(self.environ["LOOP_WATCH_NOTES"], "a") as f:
            f.write(text + "\n")

    def _end(self, why: str, over: bool) -> None:
        # The reason first: the loop reads the mark once the turn is over, and then stops for a person.
        Path(self.environ["LOOP_WATCH_MARK"]).write_text(why + "\n")
        if over:
            return self.say(f"after the turn had ended: {why}")
        try:
            first, *others = tree(int(Path(self.environ["LOOP_WATCH_PID"]).read_text()))
            os.kill(first, signal.SIGTERM)
        except (OSError, ValueError) as err:
            return self.say(f"{why}, but the turn could not be ended: {err}")
        for pid in others:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
        self.say(f"ending the turn: {why}")

    def turn_ended(self) -> None:
        """A question that is still open is settled before the loop reads what came of it."""
        self.over.set()
        if self.waiter is not None:
            self.waiter.join(10)
