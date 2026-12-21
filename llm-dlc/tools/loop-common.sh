# What feature-loop.sh sources from the root of the repo: log lines, and the live display
# of a turn with its compaction watch.

log() { printf '[%s] %s\n' "$(date '+%F %T')" "$*"; }

# Print each stream-json event as it arrives: a turn in text mode stays silent
# until it ends, which can be hours. This only displays, so it must outlive any
# line it cannot read, or a closed pipe would kill claude.
show_progress() {
  ITL_PROGRESS_SCRIPT="${BASH_SOURCE[0]}" python3 -u -c '
import datetime, json, os, signal, socket, subprocess, sys, threading, time

def say(text):
    print(time.strftime("[%F %T]"), text, flush=True)

# feature-loop.sh sets these during a turn it watches: a compaction
# with no commit since LOOP_WATCH_BASE (the change at @- when the cycle began, then
# at the last compaction) is put to the conductor when there is one (LOOP_CONDUCTOR,
# a directory, see llm-dlc/tools/conductor.py). The turn ends, with LOOP_WATCH_MARK
# saying why, on a stop from the conductor, or by rule where LOOP_WATCH_STOP is set and
# no conductor answers. Otherwise the compaction is only logged.
base = os.environ.get("LOOP_WATCH_BASE")
stop_rule = bool(os.environ.get("LOOP_WATCH_STOP"))
conductor_dir = os.environ.get("LOOP_CONDUCTOR")
conductor_wait = int(os.environ.get("FEATURE_LOOP_CONDUCTOR_WAIT") or 900)
over = threading.Event()  # the turn has ended by itself
waiter = None
recording = provisional = None
if os.environ.get("LOOP_EVENT_MARKER"):
    try:
        sys.path.insert(0, os.path.dirname(os.path.realpath(os.environ["ITL_PROGRESS_SCRIPT"])))
        import loop_events
        recording = loop_events.Progress(os.environ["LOOP_EVENT_MARKER"], os.environ["LOOP_EVENT_CLI"],
                                         os.environ.get("LOOP_TURN_KIND") == "compact")
        if os.environ.get("LOOP_TURN_CLIENT") == "claude":
            provisional = loop_events.ClaudeProgress(recording.path, recording.cli, recording.manual)
    except Exception:
        say("ITL loop observations unavailable")

# The relay is optional. Neither module loading nor a slow fallback file belongs on the turn path.
mirror = None
if os.environ.get("ITL_VIEWER_LIVE_SOCKET") or os.environ.get("ITL_VIEWER_LIVE_SPOOL"):
    try:
        sys.path.insert(0, os.path.dirname(os.path.realpath(os.environ["ITL_PROGRESS_SCRIPT"])))
        from viewer_export.live import LoopMirror
        mirror = LoopMirror()
    except Exception:
        pass

# What the turn cost (llm-dlc/tools/session_costs.py): the two clients mean different things by the cost a turn ends
# with, so every turn is recorded there once, as the cost of the turn alone with the total of its session beside it,
# and that is what the line of this display says. What is on record of the session is read now, before the client
# has written anything of this turn. A checkout without that file, or a record that cannot be written, changes
# nothing for the turn: the line then gives the figure of the client and says what it means.
costs = seen_before = clock = None
results = 0
display_started = time.monotonic()
tool_uses = 0
try:
    sys.dont_write_bytecode = True  # nothing of this display is left in the working copy of the session at work
    sys.path.insert(0, "llm-dlc/tools")
    import session_costs as costs
    # Where the time of the turn goes (tests, waits on the job queue, the rest), by this display as the events of the
    # turn arrive: kept in the row of the turn beside its cost. A checkout whose session_costs.py has no such clock
    # measures nothing, and the row then says nothing of it.
    clock = costs.TurnClock() if hasattr(costs, "TurnClock") else None
    if os.environ.get("LOOP_TURN_SESSION"):
        seen_before = costs.before(".", os.environ["LOOP_TURN_SESSION"], os.environ.get("LOOP_TURN_CLIENT"),
                                   fork_of=os.environ.get("LOOP_TURN_FORK_OF") or None,
                                   fresh=bool(os.environ.get("LOOP_TURN_FRESH")))
except Exception:
    costs = None

def turn_cost(e):
    if costs is None:
        return None
    try:
        went = {}
        if clock is not None:
            try:
                went = {"split": clock.split()}
            except Exception:
                went = {}
        return costs.account(".", e, run_dir=conductor_dir or None, seen=seen_before,
                             client=os.environ.get("LOOP_TURN_CLIENT") or None,
                             kind=os.environ.get("LOOP_TURN_KIND") or None, cycle=os.environ.get("LOOP_WATCH_CYCLE"), **went)
    except Exception as err:
        say("the cost of the turn could not be recorded (%s)" % err)
        return None

def last_change():
    # Without a snapshot: the working copy is the session at work.
    r = subprocess.run(["jj", "log", "--ignore-working-copy", "--no-graph", "-r", "@-", "-T", "change_id"],
                       capture_output=True, text=True, timeout=120)
    return r.stdout.strip() if r.returncode == 0 else None

def tree(pid):
    # The process and its descendants, so a test run it started does not outlive the turn.
    found = [pid]
    try:
        for task in os.listdir("/proc/%d/task" % pid):
            with open("/proc/%d/task/%s/children" % (pid, task)) as f:
                for child in f.read().split():
                    found += tree(int(child))
    except OSError:
        pass
    return found

def end_turn(why):
    # The reason first: the loop reads the mark once the turn is over.
    with open(os.environ["LOOP_WATCH_MARK"], "w") as f:
        f.write(why + "\n")
    try:
        with open(os.environ["LOOP_WATCH_PID"]) as f:
            pids = tree(int(f.read().strip()))
        os.kill(pids[0], signal.SIGTERM)
        for pid in pids[1:]:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
        say("ending the turn: %s" % why)
    except (OSError, ValueError) as err:
        say("%s, but the turn could not be ended: %s" % (why, err))

def keep(text):
    # For the run record, under the line of the cycle once it has one.
    if os.environ.get("LOOP_WATCH_NOTES"):
        with open(os.environ["LOOP_WATCH_NOTES"], "a") as f:
            f.write(text + "\n")

def ask_conductor(at, tokens, since, boundary):
    # A session outside the loop judges; the turn goes on while it does. Its stop ends the
    # turn. Its silence until the deadline leaves the turn running, as in a loop with no
    # conductor, unless the rule is on.
    sys.path.insert(0, "llm-dlc/tools")
    import conductor
    from pathlib import Path
    directory = Path(conductor_dir)
    elapsed = int(time.monotonic() - display_started)
    handover = os.environ.get("LOOP_WATCH_HANDOVER") or "unknown"
    asked = conductor.append_event(
        directory, type="compaction", needsVerdict=True, commitSince=False, tokens=tokens, since=since,
        compactFirst=handover, elapsedSeconds=elapsed, topLevelToolCalls=tool_uses,
        cycle=os.environ.get("LOOP_WATCH_CYCLE"),
        session=os.environ.get("LOOP_WATCH_SESSION"), transcript=os.environ.get("LOOP_WATCH_TRANSCRIPT"),
        deadline=time.time() + conductor_wait,
        question="The session compacted during the cycle, %s s into the display with %s top-level tool calls "
                 "observed. Before the first cycle, manual compaction was %s. No commit since change %s "
                 "(cycle start or last compaction). Is the work moving, or is the session stuck?"
                 % (elapsed, tool_uses, handover, since[:12]))
    say("compacted with no commit%s: asking the conductor (event %s), for up to %s s" % (at, asked["n"], conductor_wait))

    question = recording.question(boundary, asked["n"]) if recording else None

    def wait():
        global base
        verdict = None
        while verdict is None and time.time() < asked["deadline"] and not over.is_set():
            verdict = conductor.read_verdict(directory, asked["n"])
            if verdict is None:
                over.wait(1)
        if verdict is None:  # once more: the answer and the end of the turn can come together
            verdict = conductor.read_verdict(directory, asked["n"])
        if recording:
            answer = verdict["verdict"] if verdict else ("withdrawn" if over.is_set() else
                                                        "timeout-stop" if stop_rule else "timeout-continue")
            recording.decision(question, answer)
        if verdict and verdict["verdict"] == "continue":
            say("the conductor says continue: %s" % verdict["reason"])
            keep("compacted with no commit%s; the conductor let the turn go on: %s" % (at, verdict["reason"]))
            base = since  # the next compaction with no commit asks again
        elif verdict and over.is_set():
            # Nothing left to end, but the loop stops: the mark is what it reads.
            with open(os.environ["LOOP_WATCH_MARK"], "w") as f:
                f.write("compacted with no commit%s, and the conductor said stop: %s\n" % (at, verdict["reason"]))
            say("the conductor says stop, after the turn had ended: %s" % verdict["reason"])
        elif verdict:
            end_turn("compacted with no commit%s, and the conductor said stop: %s" % (at, verdict["reason"]))
        elif over.is_set():
            conductor.append_event(directory, type="withdrawn", event=asked["n"],
                                   note="the turn ended by itself before a verdict came: nothing to judge")
            say("the turn ended before the conductor answered event %s" % asked["n"])
        elif stop_rule:
            end_turn("compacted with no commit%s, and no verdict came from the conductor in %s s" % (at, conductor_wait))
        else:
            say("no verdict from the conductor in %s s: the turn goes on, as in a loop without one" % conductor_wait)
            keep("compacted with no commit%s; no verdict came from the conductor in %s s, and the turn went on" % (at, conductor_wait))
            base = since

    global waiter
    waiter = threading.Thread(target=wait, daemon=True)
    waiter.start()

def compacted(e):
    global base
    meta = e.get("compact_metadata") or e.get("compactMetadata") or {}
    trigger = meta.get("trigger", "auto")
    if not isinstance(meta, dict):
        return
    tokens = meta.get("pre_tokens", meta.get("preTokens"))
    if type(tokens) is not int or not 0 <= tokens < 2**63:
        tokens = None
    reported = meta.get("reported_input_tokens")
    at = " at %s tokens" % tokens if tokens is not None else ""
    if type(reported) is int and 0 <= reported < 2**63:
        at += " (checkpoint input %s tokens, timing unknown)" % reported
    boundary = recording.boundary(meta) if recording else None
    say("compacted (%s)%s" % (trigger, at))
    if not base or trigger == "manual":
        return
    now = last_change()
    if now is None:
        say("could not read the last commit after the compaction; going on")
    elif now != base:
        base = now
    else:
        base = None  # one question at a time: a compaction while it is open asks nothing
        if conductor_dir:
            try:
                ask_conductor(at, tokens, now, boundary)
                return
            except Exception as err:
                say("the conductor could not be asked (%s)" % err)
        if stop_rule:
            if recording:
                recording.decision(boundary, "rule-stop")
            end_turn("compacted with no commit%s" % at)
        else:
            base = now

def event(e):
    global tool_uses
    if e.get("type") == "assistant":
        sub = "subagent " if e.get("parent_tool_use_id") else ""
        for block in e["message"]["content"]:
            if block.get("type") == "text" and block["text"].strip():
                say(sub + "says: " + block["text"].strip())
            elif block.get("type") == "tool_use":
                if not sub:
                    tool_uses += 1
                i = block.get("input") or {}
                detail = i.get("description") or i.get("file_path") or i.get("command") or ""
                detail = " ".join(str(detail).split())[:100]
                say("%s%s: %s" % (sub, block.get("name"), detail))
    elif e.get("type") == "system" and e.get("subtype") == "compact_boundary":
        compacted(e)
    elif e.get("type") == "system" and e.get("subtype") == "task_notification":
        say("background task %s: %s" % (e.get("status", "done"), " ".join(str(e.get("summary", "")).split())[:100]))
    elif e.get("type") == "result":
        global results, seen_before
        results += 1
        head = "turn done: %s, %s steps, %.1f min, " % (e.get("subtype"), e.get("num_turns"), e.get("duration_ms", 0) / 60000)
        row = turn_cost(e)
        if recording:
            recording.result(e, row)
        seen_before = None  # a second result of this turn is counted from the row of the first
        if row is not None and row.get("reportedUsd") is not None:
            # The cost of this turn alone, and the total of its session beside it: the same for every client.
            say(head + costs.said(row))
        elif e.get("total_cost_usd") is None and e.get("turn_cost_usd") is None and ("total_cost_usd" in e or row is not None):
            # A client that reports tokens and no dollars (Codex): unknown stays unknown, and no figure is printed
            # that a reader of this line would add up.
            u = e.get("usage") or {}
            read = (u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0)
            say(head + "cost unknown (%s: %s tokens in, %s out)" % (e.get("client") or "client", read, u.get("output_tokens") or 0))
        else:
            # Not recorded: the figure as the client gives it, with what that client means by it.
            say(head + "$%.2f as the client reports it (%s)" % (
                e.get("total_cost_usd", 0) or 0,
                "the cost of this turn alone" if e.get("client") in ("codex", "agy") or "turn_cost_usd" in e
                else "the running total of its session, not the cost of this turn"))

def progress(row):
    if provisional:
        try:
            provisional.see(row)
        except Exception:
            provisional.failed = True

eof = False
try:
    for line in sys.stdin:
        try:
            read = json.loads(line)
        except ValueError:
            continue
        result = isinstance(read, dict) and read.get("type") == "result"
        if not result:
            progress(read)
        if clock is not None:
            try:
                clock.see(read)  # before the line is shown: a result is recorded with the calls that ended before it
            except Exception:
                pass
        try:
            if mirror is not None:
                mirror.accept(read)
        except Exception:
            pass
        try:
            event(read)
        except (ValueError, KeyError, TypeError, AttributeError):
            pass
        finally:
            # Cost accounting and the result append can outlast the coalescing
            # window. Start it only when the next read can see EOF.
            if result:
                progress(read)
    eof = True
except KeyboardInterrupt:
    pass
# A turn of a run that ended with no result (ended from outside, or its client died) cost something nobody reported:
# it is counted as a turn of unknown cost, so that what the run cost is not read as complete.
if not results and costs is not None and conductor_dir and os.environ.get("LOOP_TURN_SESSION"):
    try:
        costs.missing(".", os.environ["LOOP_TURN_SESSION"], os.environ.get("LOOP_TURN_CLIENT") or None, run_dir=conductor_dir,
                      kind=os.environ.get("LOOP_TURN_KIND") or None, cycle=os.environ.get("LOOP_WATCH_CYCLE"))
    except Exception:
        pass
# A question still open when the turn ends is settled before the loop reads what came of it.
over.set()
if provisional:
    provisional.close(eof)
if recording:
    recording.close()
if mirror is not None:
    mirror.close()
if waiter is not None:
    waiter.join(10)
'
}
