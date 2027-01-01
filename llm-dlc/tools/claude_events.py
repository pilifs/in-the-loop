"""Observe one feature-loop Claude Code turn, using the foreground recorder's parser."""
import hashlib
import json
import os
from pathlib import Path
import signal
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))


def permission_mode(argv):
    """Only the factory's known options can precede the fixed permission suffix."""
    if (len(argv) < 12 or argv[1] != "-p" or argv[3] not in ("--session-id", "--resume")
            or argv[5] != "--model" or argv[7] != "--effort"):
        return "unknown"
    args = argv[9:]
    if len(args) >= 2 and args[0] == "--autocompact" and args[1] and not args[1].startswith("-"):
        args = args[2:]
    if len(args) >= 2 and args[0] == "--settings":  # the loop's hook for a stop. Other settings could change the mode
        try:
            args = args[2:] if json.loads(args[1]).keys() == {"hooks"} else args
        except (ValueError, AttributeError):
            pass
    if args[:3] == ["--disallowedTools", "Agent", "Task"]:
        args = args[3:]
    return "auto" if args == ["--permission-mode", "auto", "--output-format", "stream-json", "--verbose"] else "unknown"


def turn_events(session, number, given, attempt):
    """What to tell the agent turn events of this launch to (factory/clients/turn_recording.py). Off unless the operator
    names this client. The client itself never gets the variable."""
    wanted = os.environ.pop("ITL_AGENT_TURNS", "")
    if "claude" not in wanted.split(","):
        return lambda *_: None
    from factory.clients import agent_client, turn_recording
    if not turn_recording.wanted("claude", dict(os.environ, ITL_AGENT_TURNS=wanted)):
        return turn_recording.silent
    return turn_recording.start("claude", session, number, given, cwd=Path.cwd(), state=agent_client.state_dir(Path.cwd()), attempt=attempt)


def own_cost(session, number, lines):
    """What the loop's display has recorded for the turn in this stream (session_costs.account), or None."""
    from factory.briefs import session_costs
    from factory.clients import turn_recording
    known = {row["key"]: row.get("turnUsd") for row in session_costs.rows_of(session_costs.ledger_path(".", session))}
    found = []
    for result in (row for row in turn_recording.heard(lines) if row.get("type") == "result" and row.get("parent_tool_use_id") is None):
        keys = (session_costs.key_of(result, kind, cycle) for kind in ("cycle", "summary", "compact", "turn") for cycle in (number, None))
        found.append(next((known[key] for key in keys if key in known), None))
    return sum(found) if found and None not in found else None


def settle(history, step, status, path):
    """Record the agent turn events of a turn that has ended. The loop writes every turn into the same file. So its lines
    count only if they are the ones that ITL has observed for this invocation."""
    if "claude" not in os.environ.get("ITL_AGENT_TURNS", "").split(","):
        return
    try:
        from factory.clients import agent_client, turn_recording
        try:
            lines = checked(history, step, path)[1]
        except Exception:
            lines = None
        turn_recording.settle(history, "claude", step, status, lines, state=agent_client.state_dir(Path.cwd()),
                              cost=lambda session, number: own_cost(session, number, lines))
    except Exception:
        print("agent turn events unavailable", file=sys.stderr)


def launch(number, purpose, argv, notify=None):
    """Record the selection before replacing this process with the loop's exact command."""
    recording, tell = None, lambda *_: None
    try:
        from client_events import Recording, now
        # Positions belong to feature-loop.sh. Never search within the prompt for flags.
        if (argv[1] != "-p" or argv[3] not in ("--session-id", "--resume")
                or argv[5] != "--model" or argv[7] != "--effort" or purpose not in ("cycle", "summary", "compact")):
            raise ValueError("unexpected loop command")
        session = argv[4]
        given = dict(client="claude", prompt=dict(sha256=hashlib.sha256(os.fsencode(argv[2])).hexdigest()),
                     model=argv[6], effort=argv[8], resumed=session if argv[3] == "--resume" else None,
                     started=now(), purpose=purpose, permissionMode=permission_mode(argv))
        if os.environ.get("ITL_EVENT_INVOCATION"):
            recording = Recording(os.environ, Path.cwd(), session, int(number), given)
            tell = turn_events(session, int(number), given, recording.attempt)
    except Exception:
        os.environ.pop("ITL_EVENT_INPUT", None)
        print("Claude selection unavailable, continuing client", file=sys.stderr)
    finally:
        os.environ.pop("ITL_EVENT_LEG", None)
        os.environ.pop("ITL_AGENT_TURNS", None)
        for key in list(os.environ):
            if key.startswith("ITL_EVENT_LOOP_"):
                del os.environ[key]

    if recording and notify is not None:
        try:
            notify.write_text(recording.attempt, encoding="ascii")
        except OSError:
            print("Claude invocation handoff unavailable, continuing client", file=sys.stderr)

    # Keep the client as ITL's direct child. Restore the signals Python
    # ignores on startup, as subprocess would do for a new process.
    for name in ("SIGPIPE", "SIGXFZ", "SIGXFSZ"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), signal.SIG_DFL)
    try:
        os.execvp(argv[0], argv)
    except OSError as error:
        tell("not_started")
        if recording:
            try:
                recording.failed()
            except Exception:
                print("Claude launch observation unavailable", file=sys.stderr)
        print("could not launch Claude Code", file=sys.stderr)
        return 127 if isinstance(error, FileNotFoundError) else 126


def checked(history, step, path):
    """The selection of this invocation and the lines of the loop's tee, if they are what ITL saw on its stdout."""
    from client_events import CLAUDE, STREAM, identity, observed_claude
    selection = identity(CLAUDE, step + "/selection")
    stream = identity(STREAM, step)
    rows = history.lookup([selection, stream])
    if selection not in rows or stream not in rows:
        raise ValueError("missing selection or stdout")
    selected, root = rows[selection], rows[stream]
    data = selected["data"]
    if (not observed_claude(root, step) or selected["kind"] != "ContextSelected"
            or selected["version"] != 1 or selected["inputs"][:1] != [step]
            or data["invocation"] != step or data["attempt"] != step):
        raise ValueError("expected this selection and its observed stdout")

    # Rust checked every top-level init against the same session and
    # kept tool pairing within each turn. Only the loop needs the ID.
    digest = hashlib.sha256()
    session, lines = None, []
    remaining = 32 * 1024 * 1024
    with path.open("rb") as source:
        while line := source.readline(2 * 1024 * 1024 + 1):
            remaining -= len(line)
            if remaining < 0 or len(line) > 2 * 1024 * 1024:
                raise ValueError("outside the recorder's stream limits")
            digest.update(line)
            lines.append(line.decode(errors="replace"))
            if session is None:
                row = json.loads(line)
                if (row.get("parent_tool_use_id") is None and row.get("type") == "system"
                        and row.get("subtype") == "init"):
                    session = row["session_id"]
    if digest.hexdigest() != root["data"]["sha256"]:
        raise ValueError("the loop and foreground recorder saw different bytes")
    if not session or session != data["session"]:
        raise ValueError("unexpected Claude session")
    return (data, root), lines


def confirm(history, step, status, path):
    """Check the loop's existing tee against ITL stdout before confirming a binding."""
    from client_events import CLAUDE, STREAM, event, identity
    (data, root), _ = checked(history, step, path)
    selection, stream = identity(CLAUDE, step + "/selection"), identity(STREAM, step)

    # These are retrospective confirmations. Leave the occurrence time
    # unspecified and use the stream positions for individual tool actions.
    supplied = event(CLAUDE, step + "/argv", "ContextSupplied",
                     dict(attempt=step, via="argv", promptSha256=data["promptSha256"]), inputs=[selection, stream])
    bound = event(CLAUDE, step + "/binding", "ThreadBound", dict(attempt=step, thread=data["session"]),
                  inputs=[identity(CLAUDE, supplied["key"])])
    outcome = {"completed": "success", "failed": "error_during_execution"}.get(root["data"]["outcome"], "unknown")
    result = event(CLAUDE, step + "/result", "ClientAttempt",
                   dict(attempt=step, outcome=outcome, loopStatus=status), inputs=[identity(CLAUDE, bound["key"])])
    return history.append([supplied, bound, result])


if __name__ == "__main__":
    if sys.argv[1] == "launch":
        if sys.argv[4] == "--notify":
            sys.exit(launch(sys.argv[2], sys.argv[3], sys.argv[6:], Path(sys.argv[5])))
        sys.exit(launch(sys.argv[2], sys.argv[3], sys.argv[4:]))
    try:
        from client_events import factory_launch
        _, mode, cli, step, status, path = sys.argv
        if mode != "confirm":
            sys.exit(1)
        history = factory_launch.destination(".", cli)
        try:
            confirm(history, step, int(status), Path(path))
        finally:
            settle(history, step, int(status), Path(path))
    except Exception:
        # No provider text, paths or parser diagnostics on the loop's console.
        sys.exit(1)
