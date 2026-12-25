# What feature-loop.sh sources from the root of the repo: log lines, the live display
# with its compaction watch, and the end of a cycle.

log() { printf '[%s] %s\n' "$(date '+%F %T')" "$*"; }

# Print each stream-json event as it arrives: a turn in text mode stays silent
# until it ends, which can be hours. This only displays, so it must outlive any
# line it cannot read, or a closed pipe would kill claude.
show_progress() {
  ITL_PROGRESS_SCRIPT="${BASH_SOURCE[0]}" python3 -u -c '
import json, os, sys, time

def say(text):
    print(time.strftime("[%F %T]"), text, flush=True)

sys.dont_write_bytecode = True  # nothing of this display is left in the working copy of the session at work
conductor_dir = os.environ.get("LOOP_CONDUCTOR")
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

# During a turn that feature-loop.sh watches, each compaction is put to the conductor
# (factory/briefs/compaction_watch.py). In any other turn it is only logged.
watch = None
if conductor_dir and os.environ.get("LOOP_WATCH_BASE"):
    try:
        sys.path.insert(0, "llm-dlc/tools")
        from factory.briefs import compaction_watch
        watch = compaction_watch.Watch(conductor_dir, os.environ["LOOP_WATCH_BASE"], say, recording)
    except Exception as err:
        say("the compactions of this turn cannot be put to the conductor (%s)" % err)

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
tool_uses = 0
try:
    sys.path.insert(0, "llm-dlc/tools")
    import session_costs as costs
    # Where the time of the turn goes (tests, waits on the job queue, the rest), by this display as the events of the
    # turn arrive: kept in the row of the turn beside its cost. A checkout whose session_costs.py has no such clock
    # measures nothing, and the row then says nothing of it.
    clock = costs.TurnClock() if hasattr(costs, "TurnClock") else None
    if os.environ.get("LOOP_TURN_SESSION"):
        seen_before = costs.before(".", os.environ["LOOP_TURN_SESSION"], os.environ.get("LOOP_TURN_CLIENT"),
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
        row = costs.account(".", e, run_dir=conductor_dir or None, seen=seen_before,
                            client=os.environ.get("LOOP_TURN_CLIENT") or None,
                            kind=os.environ.get("LOOP_TURN_KIND") or None, cycle=os.environ.get("LOOP_WATCH_CYCLE"), **went)
        # The next result of this turn is a row of its own and starts here. The same result given again gives the row it
        # had, so its time stays with the next one. An older clock cannot start again.
        if went and row.get("split") == went["split"] and hasattr(clock, "restart"):
            clock.restart()
        return row
    except Exception as err:
        say("the cost of the turn could not be recorded (%s)" % err)
        return None

def compacted(e):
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
    if watch is not None:
        watch.compacted(trigger, tokens, at, tool_uses, boundary)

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
if watch is not None:
    watch.turn_ended()
if provisional:
    provisional.close(eof)
if recording:
    recording.close()
if mirror is not None:
    mirror.close()
'
}

# Once per successful cycle. The conductor owns the whole wait, including
# its final locked read. Only the answer word goes into the decision rule.
finish_cycle() {
  local left committed=no change=none asked= result decision basis disposition run_reason
  apply_commands  # a stop left during the turn ends the run without a question
  read -r _ left <"$STATE"
  [[ "$before" != "$after" ]] && committed=yes
  if [[ "$left" != 0 ]]; then
    [[ "$committed" == yes ]] && change=$(jj log --no-graph -r @- -T 'change_id.short()')
    asked=$(python3 llm-dlc/tools/conductor.py ask "$LOOP_CONDUCTOR" run --answers continue,stop --wait "$JUDGE_WAIT" \
      "cycle=$cycle" "session=$SESSION_ID" "turn=$STATE.turn" "before=$before" "commit=$change" \
      ${client_error:+"clientError=$(one_line "$client_error")"}) || asked=
  fi
  # An empty file or truncated program can exit successfully without producing a decision.
  local format='^(continue|stop|not-asked) (watcher|timeout|unavailable|count|asked) [0-9]+ (continue|end|attention|recheck)$'
  if ! result=$(python3 -I -S -c "$CYCLE_RULE" "$committed" "$left" "$stop_asked" "${asked%%$'\t'*}" "$unwatched" "$UNWATCHED") ||
      [[ ! "$result" =~ $format ]]; then
    # Never go on without a decision. As for an idle cycle, the session keeps its full context.
    log "cycle $cycle: the rule for the end of a cycle failed, stopping; session $SESSION_ID needs attention"
    note; note "Stopped $(stamp): the rule for the end of cycle $cycle failed; session $SESSION_ID needs attention."
    exit 1
  fi
  read -r decision basis unwatched disposition <<<"$result"
  if [[ "$disposition" != recheck ]]; then
    if [[ "$basis" == watcher ]]; then
      run_reason="the watcher: ${asked#*$'\t'}"
    elif [[ "$disposition" == attention ]]; then
      run_reason="no verdict came from the watcher in ${JUDGE_WAIT}s, and the cycle made no commit"
    elif [[ "$disposition" == end ]]; then
      run_reason="no verdict came from the watcher after $unwatched cycle(s) in a row, so nothing watches the run"
    else
      run_reason="no verdict came from the watcher in ${JUDGE_WAIT}s, and the cycle committed, so the run goes on as a loop nobody watches does"
    fi
    log "cycle $cycle: the run is to $decision: $run_reason"
    note "  - decided to $decision: $run_reason"
  fi
  tell decided "cycle=$cycle" "session=$SESSION_ID" "decision=$decision" "basis=$basis" "committed=$committed" \
    "left=$left" "unwatched=$unwatched"
  if [[ -n "$cycle_selection" ]]; then
    observe_loop decision "$STATE.turn" "$cycle_invocation" "$cycle_selection" "$decision" "$basis" "$committed"
  fi
  if [[ "$disposition" == attention ]]; then
    # Before the compact, so the session keeps its full context for the person who looks at why.
    log "cycle $cycle: no commit and no verdict, stopping; session $SESSION_ID needs attention"
    note; note "Stopped $(stamp): cycle $cycle made no commit, and no verdict came from the watcher; session $SESSION_ID needs attention."
    exit 1
  fi

  if [[ "$CLIENT" == agy ]]; then
    observe_loop compact "$CLIENT" skipped-auto
    log "cycle $cycle: skipping end-of-cycle compaction for agy (agy uses automatic mid-turn compaction)"
  else
    compact_session "cycle $cycle"
    if [[ -n "$failure" ]]; then
      observe_loop compact "$CLIENT" failed
      # A cycle is one context window, so the next would start on this one's: the loop stops and says so. A run
      # that was ending here anyway still gets its summary, since its work is committed; its status is not 0.
      log "cycle $cycle: the compaction did not end well ($failure), stopping; session $SESSION_ID needs attention"
      read -r _ left <"$STATE"
      [[ "$disposition" == end || "$left" == 0 ]] && summarize
      note; note "Stopped $(stamp): the compaction after cycle $cycle did not end well: $failure; session $SESSION_ID needs attention."
      log "record of the run: $SUMMARY"
      exit 1
    fi
    observe_loop compact "$CLIENT" completed
  fi

  apply_commands
  read -r cycle remaining <"$STATE"
  if [[ "$disposition" == end ]]; then
    log "the run ends after cycle $cycle: $run_reason"
    summarize
    note; note "Ended $(stamp) after $cycle cycle(s): the run was ended there ($run_reason)."
    log "record of the run: $SUMMARY"
    exit 0
  fi
  if [[ "$remaining" == 0 ]]; then
    log "no cycles left: stopping after cycle $cycle"
    summarize
    note; note "Ended $(stamp) after $cycle cycle(s)."
    log "record of the run: $SUMMARY"
    exit 0
  fi
}
