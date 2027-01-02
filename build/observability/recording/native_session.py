"""Opt a terminal launch into private ITL hook observations. Never read provider history."""
import argparse
import hashlib
import json
import os
from collections import Counter
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys

TOOLS = Path(__file__).resolve().parents[3] / "llm-dlc/tools"
sys.path.insert(0, str(TOOLS))
import native_events
from itl_events import Events, event, identity


MAX_INPUT = 2 * 1024 * 1024
LABEL = r"[A-Za-z0-9_-]{8,64}"
PREFIX = re.compile(r"^python3 -IB llm-dlc/tools/native_session\.py command (" + LABEL + r") -- ")
SOURCE = "native-command"


def _require(valid):
    if not valid:
        raise ValueError("invalid native recording context")


def _context(client):
    env = os.environ
    _require(client in native_events.HOOKS and env.get("ITL_EVENT_NATIVE") == client
             and not any(env.get("ITL_EVENT_" + k) for k in ("INPUT", "LEG", "RUN", "PHASE")))
    root = Path(env["ITL_EVENT_NATIVE_ROOT"])
    _require(root.is_absolute() and root.resolve(strict=True) == root and Path.cwd().resolve().is_relative_to(root))
    history, invocation = Events.launched(root, timeout=2)
    _require(re.fullmatch("[a-f0-9]{32}", invocation) and invocation == env["ITL_EVENT_NATIVE_ID"]
             and re.fullmatch("[a-f0-9]{64}", env["ITL_EVENT_START"])
             and history.executable == env["ITL_EVENT_NATIVE_CLI"])
    return history, invocation


def _unique(items):
    result = dict(items)
    _require(len(items) == len(result))
    return result


def _token(invocation, label):
    return hashlib.sha256((invocation + "\0" + label).encode()).hexdigest()[:32]


def _marker(row, invocation, payload):
    # Only an explicit fixed prefix may declare a context. Never copy or
    # rewrite the command. Dynamic shell expansions cannot identify a call.
    data = row["data"]
    if row["kind"] != "ToolStarted" or data["tool"] != "command_execution" or not data["call"]:
        return
    if row["source"] == "native/agy":
        args = payload["toolCall"].get("args")
    else:
        args = payload.get("tool_input")
    if not isinstance(args, dict):
        return
    text = args.get("command")
    if row["source"] == "native/agy" and "CommandLine" in args:
        if text is not None and text != args["CommandLine"]:
            return
        text = args["CommandLine"]
    match = PREFIX.match(text) if isinstance(text, str) else None
    if match:
        token = _token(invocation, match[1])
        ref = identity(row["source"], row["key"])
        return event(SOURCE, token + "/" + ref, "CommandContext", {}, inputs=[invocation, ref])


def observe(client, raw):
    history, invocation = _context(client)
    _require(0 < len(raw) <= MAX_INPUT)
    payload = json.loads(raw, object_pairs_hook=_unique)
    row = native_events.make_event(client, invocation, payload)
    _require(row)
    marker = _marker(row, invocation, payload)
    history.append([row, marker] if marker else [row])


def hook(client):
    """A passive hook must never grant access, veto a tool or echo a private error."""
    try:
        observe(client, sys.stdin.buffer.read(MAX_INPUT + 1))
    except Exception:
        print("ITL native observation unavailable.", file=sys.stderr)
    # agy interprets an empty decision object as a veto in some releases.
    # Silence preserves the policy of the separate safety guard.
    if client != "agy":
        print("{}")


def command_context(history, invocation, client, label):
    """A reused label, missing pre-hook or already-finished tool is ambiguous."""
    _require(re.fullmatch(LABEL, label))
    token = _token(invocation, label)
    rows = history.read(focus=invocation, sources=[SOURCE, "native/" + client])
    refs = [r for r in rows if r["source"] == SOURCE and r["key"].startswith(token + "/")]
    marker, = refs
    parent, start = marker["inputs"]
    _require(marker["kind"] == "CommandContext" and marker["version"] == 1 and parent == invocation
             and marker["key"] == token + "/" + start and not marker["data"])
    matches = [tool for session in native_events.project(rows) if session["invocation"] == invocation
               for tool in session["tools"] if tool["start"] == start]
    tool, = matches
    _require(tool["state"] == "open" and tool["call"] and tool["tool"] == "command_execution")
    # Prove the exact worktree and launch revision before passing an input
    # to the child. A duplicate, timeout or denied append supplies no context.
    claim = event(SOURCE, "claim/" + token, "CommandClaimed", {}, inputs=[invocation, marker["id"]])
    _require(history.append([claim]) == [identity(SOURCE, claim["key"])])
    return start


def command(label, argv):
    _require(argv)
    env = dict(os.environ)
    env.pop("ITL_EVENT_INPUT", None)
    try:
        client = env["ITL_EVENT_NATIVE"]
        history, invocation = _context(client)
        env["ITL_EVENT_INPUT"] = command_context(history, invocation, client, label)
    except Exception:
        print("ITL native command context unavailable. Continuing without turn attribution.", file=sys.stderr)
    os.execvpe(argv[0], argv, env)


def reports(rows, *, on_gap=None):
    """Join cooperating domain observations to explicit tool inputs within this stream."""
    sessions = native_events.project(rows, on_gap=on_gap)
    owners, finishes = {}, {}
    for session in sessions:
        session["actions"] = []
        turns = {t["turn"]: t for t in session["turns"] if t["state"] != "conflict"}
        for tool in session["tools"]:
            if tool["start"] and tool["call"] and tool["tool"] == "command_execution":
                turn = turns.get(tool["turn"])
                owners[tool["start"]] = (session, turn and turn["prompt"])
                if tool["finish"]:
                    finishes[tool["finish"]] = tool["start"]
    # Match only a previously declared marker and its one-use claim. A
    # domain event alone cannot establish that the hook ran for this command.
    markers, claimed, tokens = {}, set(), Counter()
    started, finished = set(), set()
    for row in rows:
        source, kind = row["source"], row["kind"]
        if row["id"] in owners:
            started.add(row["id"])
        elif row["id"] in finishes:
            finished.add(finishes[row["id"]])
        if source == SOURCE:
            refs = row["inputs"]
            token, slash, target = row["key"].partition("/")
            # As in command_context, a second candidate makes the label
            # ambiguous even when that candidate is malformed.
            if refs and slash and re.fullmatch("[0-9a-f]{32}", token):
                tokens[refs[0], token] += 1
            if (row["version"] != 1 or len(refs) != 2 or row["data"]
                    or row["id"] != identity(SOURCE, row["key"])):
                continue
            invocation, ref = refs
            if kind == "CommandContext" and target == ref and ref in started:
                if owners[ref][0]["invocation"] == invocation:
                    markers[row["id"]] = (invocation, token, ref)
            elif kind == "CommandClaimed" and ref in markers:
                parent, token, tool = markers[ref]
                if (parent == invocation and row["key"] == "claim/" + token and tokens[parent, token] == 1
                        and tool not in finished):
                    claimed.add(tool)
            continue
        if row["version"] != 1 or not (
                (source == "jobs/direct" and kind == "JobSubmitted")
                or (source == "jobs/batch" and kind == "BatchSubmitted")
                or (source == "job-attempts/direct" and kind == "JobSubmissionAttempted")
                or (source == "job-attempts/batch" and kind == "BatchSubmissionAttempted")
                or (source == "plan-attempts" and kind in ("PlanOperationAttempted", "PlanOperationFinished"))
                or (source == "test-runs" and kind in ("TestRunRequested", "TestRunFinished"))
                or (source.startswith("java/") and kind in ("PlanChecked", "PlanCheckBlocked", "PlanRevisionApplied"))):
            continue
        linked = [key for key in row["inputs"] if key in owners]
        if len(linked) != 1 or linked[0] not in claimed:
            continue
        session, prompt = owners[linked[0]]
        if session["invocation"] in row["inputs"]:
            session["actions"].append(dict(event=row["id"], kind=kind, tool=linked[0], prompt=prompt))
    return sessions


def counts(sessions):
    events = sum(len(s["events"]) for s in sessions)
    if not events:
        return "No native hooks observed. Check project trust and hook availability. Process coverage only."
    tools = [t for s in sessions for t in s["tools"]]
    paired = sum(t["state"] == "paired" for t in tools)
    prompts = sum(i["kind"] == "PromptSubmitted" for s in sessions for i in s["events"])
    actions = sum(len(s["actions"]) for s in sessions)
    return (f"Native observations {events} · prompts {prompts} · paired tools {paired}/{len(tools)}"
            f" · explicit domain links {actions} · gaps {sum(len(s['gaps']) for s in sessions)}")


def launch(args):
    _require(args.session is None or bool(args.session.strip()))
    _require(sys.stdin.isatty() and sys.stdout.isatty())
    exe = shutil.which(args.client)
    _require(exe and args.itl.is_absolute() and not os.environ.get("ITL_EVENT_LEG"))
    cli = args.itl.resolve(strict=True)
    root = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"],
                                        stderr=subprocess.DEVNULL, timeout=5).decode().strip()).resolve(strict=True)
    _require(root == TOOLS.parents[1])
    invocation = secrets.token_hex(16)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("FEATURE_LOOP_", "ITL_EVENT_"))
           and k != "AGENT_CLIENT_ITL_JOURNAL_WRITE"}
    env.update(ITL_EVENT_NATIVE=args.client, ITL_EVENT_NATIVE_ID=invocation,
               ITL_EVENT_NATIVE_ROOT=str(root), ITL_EVENT_NATIVE_CLI=str(cli), ITL_EVENT_ATTEMPTS="1")
    if args.roster:
        sys.path.insert(0, str(root / "jobs"))
        import attempt_roster
        attempt_roster.private(args.roster)
        env["ITL_EVENT_ATTEMPT_ROSTER"] = str(args.roster)
    group = ["--session", args.session] if args.session is not None else []
    child = subprocess.Popen([cli, "run", "--once", invocation, *group, "--events",
                              "--label", "native " + args.client, "--", exe, *args.args], env=env)
    while True:
        try:
            status = child.wait()
            break
        except KeyboardInterrupt:
            # The client and harness already received this terminal signal.
            continue
    try:
        history = Events(root, cli, timeout=5)
        session = history.tools(invocation)["session"]
        items = [s for s in reports(history.read(focus=invocation)) if s["invocation"] == invocation]
        print(f"ITL session {session} · invocation {invocation}", file=sys.stderr)
        print(counts(items), file=sys.stderr)
    except Exception:
        print("ITL readback unavailable. Do not repeat the session to recover observations.", file=sys.stderr)
    return status if status >= 0 else 128 - status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    run = sub.add_parser("run", help="open a native terminal client with a fresh guarded ITL invocation")
    run.add_argument("--itl", required=True, type=Path)
    run.add_argument("--session", help="existing ITL session, independent of the provider resume arguments")
    run.add_argument("--roster", type=Path, help="optional absolute private attempt directory")
    run.add_argument("client", choices=native_events.HOOKS)
    run.add_argument("args", nargs=argparse.REMAINDER)
    show = sub.add_parser("show", help="inspect a worktree or a saved copy")
    show.add_argument("--itl", required=True, type=Path)
    show.add_argument("--invocation")
    show.add_argument("--offline", type=Path)
    show.add_argument("--at")
    show.add_argument("--json", action="store_true")
    observe_hook = sub.add_parser("hook", help="project hook entry point")
    observe_hook.add_argument("client", choices=native_events.HOOKS)
    wrap = sub.add_parser("command", help="declare an exact one-use native command context")
    wrap.add_argument("label")
    wrap.add_argument("args", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    try:
        if args.action == "hook":
            hook(args.client)
        elif args.action == "command":
            command(args.label, args.args)
        elif args.action == "run":
            return launch(args)
        else:
            _require(args.itl.is_absolute())
            _require(args.invocation is None or bool(args.invocation.strip()))
            rows = Events(Path.cwd(), args.itl, timeout=30).read(offline=args.offline, at=args.at,
                                                               focus=args.invocation)
            sessions = [s for s in reports(rows) if not args.invocation or s["invocation"] == args.invocation]
            print(json.dumps(sessions, sort_keys=True) if args.json else counts(sessions))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        parser.exit(1, "ITL native operation unavailable. Check the worktree, executable and launch context.\n")


if __name__ == "__main__":
    sys.exit(main())
