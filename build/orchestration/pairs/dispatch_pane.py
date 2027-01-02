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
from factory.services import python_limit_start as processes
from factory.services.dispatch_installation import home

TMUX = ("/usr/bin/tmux",)
PROMPT = {"claude": "❯", "codex": "›", "agy": ">"}
# A modal dismissal can also consume Enter. An ambiguous mention in visible output
# deliberately refuses the operation rather than risking submission into a dialog.
BUSY = "#{C/ri:esc to (interrupt|cancel|stop|dismiss)}"
SETTLE_SECONDS = 5
IDENTITY = "#{pid} #{pane_id} #{pane_pid} #{pane_tty} #{pane_current_command}"
FIELDS = (IDENTITY + " #{pane_dead} #{pane_in_mode} #{pane_input_off} #{pane_synchronized}"
          " #{cursor_flag} #{cursor_x} #{cursor_y} " + BUSY)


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
        parts = line.split()
        require(len(parts) == 5, "Unexpected tmux address.")
        server, target, leader, tty, command = parts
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
            opened = processes.conversations(client, pid, home(), standard_home=True)
            if actor["id"] not in opened:
                continue
            require(opened == {actor["id"]}, "This terminal has several conversations. Check it directly.")
            matches.append(Pane(*terminals[tty], pid, began))
        except (OSError, ValueError, KeyError):
            continue
    require(len(matches) <= 1, "Several terminals claim this conversation.")
    return matches[0] if matches else None


def verify(pane, actor):
    try:
        fields = Path(f"/proc/{pane.pid}/stat").read_text().rpartition(")")[2].split()
        ok = (fields[19] == pane.started and fields[2] == fields[5] and fields[5] != "-1"
              and int(fields[4]) == os.stat(pane.tty).st_rdev
              and os.readlink(f"/proc/{pane.pid}/fd/0") == pane.tty
              and processes.name_of(pane.pid) == pane.client
              and processes.conversations(pane.client, pane.pid, home(), standard_home=True) == {actor["id"]})
    except (OSError, ValueError, KeyError, IndexError):
        ok = False
    require(ok, "Foreground client or conversation changed.")


def address(pane, column, *, min_width=0, redrawing=False):
    expected = [pane.server, pane.target, pane.leader, pane.tty, pane.client, "0", "0", "0", "0"]
    fields = tmux("display-message", "-p", "-t", pane.target, FIELDS + " #{pane_width}").split()
    require(len(fields) == 14 and fields[:9] == expected and fields[9] in ("0", "1")
            and fields[10].isdecimal() and fields[11].isdecimal() and fields[12] == "0"
            and fields[13].isdecimal() and int(fields[13]) > min_width,
            "Client busy, prompt unavailable or tmux target changed.")
    if fields[9:11] != ["1", str(column)]:
        require(redrawing, "Prompt cursor unavailable. Check the client.")
        return None
    return fields[11]


def _sgr_dim(params, dim):
    if not params:
        return False
    tokens = params.split(";")
    i = 0
    while i < len(tokens):
        token = tokens[i]
        head = token.split(":", 1)[0]
        code = int(head) if head else 0
        if code in (38, 48, 58) and ":" not in token:
            kind = tokens[i + 1] if i + 1 < len(tokens) else ""
            i += 3 if kind == "5" else 5 if kind == "2" else 1
            continue
        if code in (0, 22):
            dim = False
        elif code == 2:
            dim = True
        i += 1
    return dim


def prompt(line, client):
    """Compare only the cursor row. Ignore dim completion hints, never ordinary draft text."""
    visible = []
    dim = False
    for part in re.split(r"(\x1b\[[0-9;:]*m)", line):
        if part.startswith("\x1b["):
            dim = _sgr_dim(part[2:-1], dim)
        elif not dim:
            visible.append(part)
    return "".join(visible).replace("\xa0", " ").rstrip() == PROMPT[client]


def send(pane, row, *, submit, change=None):
    literal = command(pane.client, change)
    column, keys = (2 + len(literal), "Enter") if submit else (2, f"-l '{literal}'")
    # Repeat the tmux checks inside the same server command that sends the keys.
    expected = f"{pane.server} {pane.target} {pane.leader} {pane.tty} {pane.client} 0 0 0 0 1 {column} {row} 0"
    width = "#{e|>|:#{pane_width}," + str(2 + len(literal)) + "}"
    condition = "#{&&:" + width + ",#{==:" + FIELDS + "," + expected + "}}"
    if submit:
        # Check the exact cursor row. C/r returns the first match in the pane, so an
        # earlier identical command in scrollback would otherwise block Enter after typing.
        space = "[ \xa0]"
        pattern = "^" + PROMPT[pane.client] + space + literal.replace(" ", space) + space + "*$"
        line = tmux("capture-pane", "-p", "-t", pane.target, "-S", row, "-E", row).removesuffix("\n")
        require(re.fullmatch(pattern, line), "Client changed. Inspect the prompt before continuing.")
        first = tmux("display-message", "-p", "-t", pane.target, "#{C/r:" + pattern + "}").strip()
        target_row = int(row) + 1
        require(first.isdecimal() and 1 <= int(first) <= target_row,
                "Client changed. Inspect the prompt before continuing.")
        if int(first) == target_row:
            condition = "#{&&:" + condition + ",#{==:#{C/r:" + pattern + "}," + str(target_row) + "}}"
    result = tmux("if-shell", "-F", "-t", pane.target, condition,
                  f"send-keys -t {pane.target} {keys}", "display-message -p refused")
    require(not result, "Client changed. Inspect the prompt before continuing.")


def compact(pane, actor, check, dry_run):
    return submit(pane, actor, check, dry_run, None)


def empty_row(pane, actor, check, column, settle):
    """Wait only for the first Claude command to release the same prompt. Never repeat input."""
    end = time.monotonic() + SETTLE_SECONDS
    while True:
        check()
        verify(pane, actor)
        row = address(pane, 2, min_width=column, redrawing=settle)
        if settle:
            require(time.monotonic() < end, "Claude prompt did not return. Check the window before setting effort.")
        if row is not None:
            # Never retain, report or include the prompt in an exception.
            line = tmux("capture-pane", "-p", "-e", "-t", pane.target, "-S", row, "-E", row)
            require(prompt(line, pane.client), "No empty prompt. Check the client.")
            return row
        time.sleep(.08)


def submit(pane, actor, check, dry_run, change, *, settle=False):
    literal = command(pane.client, change)
    column = 2 + len(literal)
    row = empty_row(pane, actor, check, column, settle)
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
