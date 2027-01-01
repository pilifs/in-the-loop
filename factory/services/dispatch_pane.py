"""Send a fixed native control to one conversation in a dedicated tmux client."""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import re
import subprocess
import time

from factory.base.problem import Problem
from factory.rules.pair_dispatch import require
from factory.rules.dispatch_settings import command
from . import python_limit_start as processes
from .dispatch_installation import home

TMUX = ("/usr/bin/tmux",)
PROMPT = {"claude": "❯", "codex": "›", "agy": ">"}
BUSY = "#{C/ri:esc to (interrupt|cancel|stop)}"
IDENTITY = "#{pid} #{pane_id} #{pane_pid} #{pane_tty} #{pane_current_command}"
FIELDS = (IDENTITY + " #{pane_dead} #{pane_in_mode} #{pane_input_off} #{cursor_flag} #{cursor_x} #{cursor_y} " + BUSY)


def tmux(*words, optional=False):
    result = subprocess.run([*TMUX, *words], stdin=subprocess.DEVNULL, capture_output=True, timeout=2)
    if optional and result.returncode:
        return ""
    require(result.returncode == 0, "Cannot check the tmux client.")
    return result.stdout.decode("utf-8")


@dataclass(frozen=True)
class Pane:
    server: str
    target: str
    leader: str
    tty: str
    client: str
    pid: int
    started: str


def locate(actor):
    """A window label or a shared server holding the thread cannot identify a terminal."""
    client = actor["client"]
    require(client in PROMPT, "Unknown compact client.")
    rows = tmux("list-panes", "-a", "-F", IDENTITY, "-f", "#{==:#{pane_current_command}," + client + "}",
                optional=client == "codex")
    if not rows:
        return None
    terminals = {}
    for line in rows.splitlines():
        server, target, leader, tty, command, *_ = line.split()
        require(command == client and re.fullmatch(r"%[0-9]+", target) and re.fullmatch(r"/dev/pts/[0-9]+", tty)
                and server.isdecimal() and leader.isdecimal(), "Unexpected tmux address.")
        terminals[tty] = server, target, leader, tty, command
    matches = []
    for path in Path("/proc").iterdir():
        try:
            if not path.name.isdecimal() or path.stat().st_uid != os.getuid() or processes.name_of(path.name) != client:
                continue
            pid = int(path.name)
            began = processes.stat(pid)[1]
            tty = os.readlink(path / "fd/0")
            if tty not in terminals:
                continue
            opened = processes.conversations(client, pid, home())
            if actor["id"] not in opened:
                continue
            require(opened == {actor["id"]}, "This terminal has several conversations. Check it directly.")
            matches.append(Pane(*terminals[tty], pid, began))
        except (OSError, ValueError, KeyError):
            continue
    require(len(matches) <= 1, "Several terminals claim this conversation.")
    return matches[0] if matches else None


def verify(pane, actor):
    fields = Path(f"/proc/{pane.pid}/stat").read_text().rpartition(")")[2].split()
    require(fields[19] == pane.started and fields[2] == fields[5] and fields[5] != "-1"
            and int(fields[4]) == os.stat(pane.tty).st_rdev
            and os.readlink(f"/proc/{pane.pid}/fd/0") == pane.tty
            and processes.name_of(pane.pid) == pane.client
            and processes.conversations(pane.client, pane.pid, home()) == {actor["id"]},
            "Foreground client or conversation changed.")


def address(pane, column):
    expected = [pane.server, pane.target, pane.leader, pane.tty, pane.client, "0", "0", "0", "1", str(column)]
    fields = tmux("display-message", "-p", "-t", pane.target, FIELDS).split()
    require(len(fields) == 12 and fields[:10] == expected and fields[10].isdecimal() and fields[11] == "0",
            "Client busy, prompt unavailable or tmux target changed.")
    return fields[10]


def prompt(line, client):
    """Compare only the cursor row. Ignore dim completion hints, never ordinary draft text."""
    visible = []
    dim = False
    for part in re.split(r"(\x1b\[[0-9;]*m)", line):
        if part.startswith("\x1b["):
            if part in ("\x1b[0m", "\x1b[m", "\x1b[22m"):
                dim = False
            elif part == "\x1b[2m":
                dim = True
        elif not dim:
            visible.append(part)
    return "".join(visible).replace("\xa0", " ").rstrip() == PROMPT[client]


def send(pane, row, *, submit, change=None):
    literal = command(pane.client, change)
    column, keys = (2 + len(literal), "Enter") if submit else (2, f"-l '{literal}'")
    # Repeat the tmux checks inside the same server command that sends the keys.
    expected = f"{pane.server} {pane.target} {pane.leader} {pane.tty} {pane.client} 0 0 0 1 {column} {row} 0"
    condition = "#{==:" + FIELDS + "," + expected + "}"
    if submit:
        # Require the complete literal on the cursor row, including after a redraw.
        space = "[ \xa0]"
        pattern = "^" + PROMPT[pane.client] + space + literal.replace(" ", space) + space + "*$"
        condition = "#{&&:" + condition + ",#{==:#{C/r:" + pattern + "}," + str(int(row) + 1) + "}}"
    result = tmux("if-shell", "-F", "-t", pane.target, condition,
                  f"send-keys -t {pane.target} {keys}", "display-message -p refused")
    require(not result, "Client changed. Inspect the prompt before continuing.")


def compact(pane, actor, check, dry_run):
    return submit(pane, actor, check, dry_run, None)


def submit(pane, actor, check, dry_run, change):
    literal = command(pane.client, change)
    column = 2 + len(literal)
    check()
    verify(pane, actor)
    row = address(pane, 2)
    # Never retain, report or include the prompt in an exception.
    line = tmux("capture-pane", "-p", "-e", "-t", pane.target, "-S", row, "-E", row)
    require(prompt(line, pane.client), "No empty prompt. Check the client.")
    if dry_run:
        return f"tmux {pane.target} · no input sent"
    try:
        send(pane, row, submit=False, change=change)
        # A pasted newline can become part of a draft. Wait for the application's echo.
        end = time.monotonic() + 2
        while time.monotonic() < end:
            fields = tmux("display-message", "-p", "-t", pane.target, "#{cursor_x}").strip()
            if fields == str(column):
                break
            time.sleep(.04)
        else:
            raise Problem("No command echo.")
        check()
        verify(pane, actor)
        send(pane, address(pane, column), submit=True, change=change)
    except (Exception, KeyboardInterrupt):
        raise Problem("Submission unconfirmed. Inspect the client for partial input before continuing.") from None
    return f"tmux {pane.target} · {literal} submitted · check completion in the client"
