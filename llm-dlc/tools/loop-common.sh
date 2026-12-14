# What feature-loop.sh sources from the root of the repo: log lines, and the live display
# of a turn with its compaction watch.

log() { printf '[%s] %s\n' "$(date '+%F %T')" "$*"; }

# Print each stream-json event as it arrives: a turn in text mode stays silent
# until it ends, which can be hours. This only displays, so it must outlive any
# line it cannot read, or a closed pipe would kill claude.
show_progress() {
  python3 -u -c '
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

# Optional nonblocking local channel for continuous viewer export.
# Mirrors normalized events before console formatting; a missing, slow, or full relay can never stall the loop.
live_sock_path = os.environ.get("ITL_VIEWER_LIVE_SOCKET") or ""
live_spool_path = os.environ.get("ITL_VIEWER_LIVE_SPOOL") or ""
live_text_enrolled = os.environ.get("ITL_VIEWER_LIVE_TEXT") == "enrolled"
try:
    live_max_spool = int(os.environ.get("ITL_VIEWER_LIVE_MAX_SPOOL_BYTES") or 2097152)
except ValueError:
    live_max_spool = 2097152
live_sock = None
if live_sock_path:
    try:
        live_sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        live_sock.setblocking(False)
    except OSError:
        live_sock = None

def _send_live(record):
    if not live_sock_path and not live_spool_path:
        return
    try:
        raw = (json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
    except Exception:
        return
    if live_sock is not None and live_sock_path:
        try:
            live_sock.sendto(raw[:65000], live_sock_path)
        except OSError:
            pass
    if live_spool_path:
        try:
            fd = os.open(live_spool_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NONBLOCK, 0o600)
            try:
                if os.fstat(fd).st_size + len(raw) <= live_max_spool:
                    os.write(fd, raw)
            finally:
                os.close(fd)
        except OSError:
            pass

def mirror_live(e):
    if not live_sock_path and not live_spool_path:
        return
    now_dt = datetime.datetime.now(datetime.timezone.utc)
    at = now_dt.strftime("%Y-%m-%dT%H:%M:%S") + f".{now_dt.microsecond // 1000:03d}Z"
    meta = {
        "at": at,
        "session": os.environ.get("LOOP_TURN_SESSION") or None,
        "client": os.environ.get("LOOP_TURN_CLIENT") or None,
        "step": os.environ.get("ITL_VIEWER_LIVE_PHASE") or os.environ.get("LOOP_TURN_KIND") or None,
        "run": os.environ.get("ITL_VIEWER_LIVE_RUN") or (os.path.basename(conductor_dir) if conductor_dir else None),
        "entry": os.environ.get("ITL_VIEWER_LIVE_ENTRY") or None,
        "cause": os.environ.get("ITL_VIEWER_LIVE_CAUSE") or None,
        "headless": True,
    }
    etype = e.get("type")
    if etype == "assistant":
        who = "subagent" if e.get("parent_tool_use_id") else "agent"
        msg = e.get("message") or {}
        content = msg.get("content") or []
        for block in content:
            if not isinstance(block, dict):
                continue
            btype = block.get("type")
            if btype == "tool_use":
                _send_live({**meta, "kind": "tool", "who": who, "tool_name": str(block.get("name") or "other")})
            elif btype == "text":
                txt = block.get("text") or ""
                if isinstance(txt, str) and txt.strip():
                    _send_live({**meta, "kind": "reply", "who": who, "text": txt if live_text_enrolled else ""})
    elif etype == "user":
        msg = e.get("message") or {}
        content = msg.get("content") or []
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") == "tool_result" and block.get("is_error"):
                    _send_live({**meta, "kind": "error", "who": "agent", "text": ""})
    elif etype == "system" and e.get("subtype") == "compact_boundary":
        _send_live({**meta, "kind": "compaction", "who": "system", "text": "Context compacted"})
    elif etype == "system" and e.get("subtype") == "task_notification":
        _send_live({**meta, "kind": "tool", "who": "system", "tool_name": "background-task"})
    elif etype == "result":
        _send_live({**meta, "kind": "lifecycle", "who": "agent", "subtype": e.get("subtype"), "is_error": bool(e.get("is_error"))})

# What the turn cost (llm-dlc/tools/session_costs.py): the two clients mean different things by the cost a turn ends
# with, so every turn is recorded there once, as the cost of the turn alone with the total of its session beside it,
# and that is what the line of this display says. What is on record of the session is read now, before the client
# has written anything of this turn. A checkout without that file, or a record that cannot be written, changes
# nothing for the turn: the line then gives the figure of the client and says what it means.
costs = seen_before = clock = None
results = 0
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

def ask_conductor(at, tokens, since):
    # A session outside the loop judges; the turn goes on while it does. Its stop ends the
    # turn. Its silence until the deadline leaves the turn running, as in a loop with no
    # conductor, unless the rule is on.
    sys.path.insert(0, "llm-dlc/tools")
    import conductor
    from pathlib import Path
    directory = Path(conductor_dir)
    asked = conductor.append_event(
        directory, type="compaction", needsVerdict=True, commitSince=False, tokens=tokens, since=since,
        cycle=os.environ.get("LOOP_WATCH_CYCLE"),
        session=os.environ.get("LOOP_WATCH_SESSION"), transcript=os.environ.get("LOOP_WATCH_TRANSCRIPT"),
        deadline=time.time() + conductor_wait,
        question="The session compacted itself with no commit since change %s (where the cycle began, or the last "
                 "compaction was). Is the work moving, or is the session stuck?" % since[:12])
    say("compacted with no commit%s: asking the conductor (event %s), for up to %s s" % (at, asked["n"], conductor_wait))

    def wait():
        global base
        verdict = None
        while verdict is None and time.time() < asked["deadline"] and not over.is_set():
            verdict = conductor.read_verdict(directory, asked["n"])
            if verdict is None:
                over.wait(1)
        if verdict is None:  # once more: the answer and the end of the turn can come together
            verdict = conductor.read_verdict(directory, asked["n"])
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
    tokens = meta.get("pre_tokens") or meta.get("preTokens")
    at = " at %s tokens" % tokens if tokens else ""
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
                ask_conductor(at, tokens, now)
                return
            except Exception as err:
                say("the conductor could not be asked (%s)" % err)
        if stop_rule:
            end_turn("compacted with no commit%s" % at)
        else:
            base = now

def event(e):
    if e.get("type") == "assistant":
        sub = "subagent " if e.get("parent_tool_use_id") else ""
        for block in e["message"]["content"]:
            if block.get("type") == "text" and block["text"].strip():
                say(sub + "says: " + block["text"].strip())
            elif block.get("type") == "tool_use":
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

try:
    for line in sys.stdin:
        try:
            read = json.loads(line)
        except ValueError:
            continue
        if clock is not None:
            try:
                clock.see(read)  # before the line is shown: a result is recorded with the calls that ended before it
            except Exception:
                pass
        try:
            mirror_live(read)  # before console formatting: optional nonblocking mirror
        except Exception:
            pass
        try:
            event(read)
        except (ValueError, KeyError, TypeError, AttributeError):
            pass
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
if waiter is not None:
    waiter.join(10)
'
}
