"""Optional launch attribution for the factory's local observation hooks."""
import errno
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from itl_events import Events, LaunchUnavailable, event, identity

# Allow the journal's two-second lock wait plus time for verification.
# This applies to each optional observation, never to the observed command.
OBSERVER_TIMEOUT = 5


def roster_error(exc):
    """The journal may outlive the failed receipt. Retain no path or provider text."""
    if isinstance(exc, PermissionError) or isinstance(exc, OSError) and exc.errno == errno.EROFS:
        return "denied"
    return "unconfirmed"


def join(root):
    """Record what this command does if the agent that runs it is recorded, without a wrapper around it.

    A recorder that the caller chose stays. itl finds the agent's session here and again for each event.
    An older itl knows no such command and answers with an error, which means no.
    """
    if os.environ.get("ITL_HOOKS") == "off" or os.environ.get("ITL_UNDER_TEST"):
        return
    if any(name.startswith("ITL_EVENT_") for name in os.environ):
        return
    try:
        # As for the installed hook, only use an absolute path outside the checkout.
        found = shutil.which("itl")
        if not found or not os.path.isabs(found):
            return
        cli = Path(found).resolve()
        if cli.is_relative_to(Path(root).resolve()):
            return
        answer = subprocess.run([str(cli), "agents", "session"], cwd=root, stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=OBSERVER_TIMEOUT)
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        return
    if answer.returncode == 0 and re.fullmatch(rb"[0-9a-f]{32}\n?", answer.stdout):
        os.environ.update(ITL_EVENT_CLI=str(cli), ITL_EVENT_ATTEMPTS="1")


def destination(root, cli=None):
    cli = Path(os.environ["ITL_EVENT_CLI"] if cli is None else cli)
    if not cli.is_absolute():
        raise ValueError("ITL_EVENT_CLI must be absolute")
    return Events(root, cli, timeout=OBSERVER_TIMEOUT)


def guarded(history, invocation):
    """Use the launch guard only for this wrapper's own reference."""
    if not invocation or not os.environ.get("ITL_EVENT_START") or invocation != os.environ.get("ITL_EVENT_INVOCATION"):
        return history
    # Programmatic callers can supply a history with their own limit.
    bound, _ = Events.launched(history.root, timeout=getattr(history, "timeout", OBSERVER_TIMEOUT))
    if bound.executable != history.executable:
        raise ValueError("different event recorder for launch")
    return bound


def gap(ref):
    """Keep one diagnostic with the local observation, without copying foreign IDs."""
    return event("factory-launch", ref, "LaunchUnconfirmed", {}, inputs=[ref])


def warn():
    print("ITL launch unavailable. Recorded local observations without attribution. "
          "Run itl in the target worktree to connect the session.", file=sys.stderr)


def observe(history, rows, *, invocation, index=0):
    """Only the supplied row receives ambient references. Preserve all native inputs."""
    row = rows[index]
    ambient = [i for i in (invocation, os.environ.get("ITL_EVENT_INPUT")) if i]
    batch = rows.copy()
    batch[index] = dict(row, inputs=list(dict.fromkeys(row["inputs"] + ambient)))
    try:
        return guarded(history, invocation).append(batch)
    except LaunchUnavailable:
        # The writer refused the whole batch before staging any events.
        # Never retry an ambiguous failure or repeat the underlying action.
        ref = identity(row["source"], row["key"])
        added = history.append([*rows, gap(ref)])
        warn()
        return added
