"""Switch the memory limit for an agent's own Python scripts on and off, and say what it really protects (VF-152).

    python3 -m factory.services.python_limit on NAME     only a person, in their own terminal
    python3 -m factory.services.python_limit off NAME

NAME is the agent's name in `factory pairs`, whose journal knows its conversation. Two files go into Python's user site: a
copy of `python_limit_start.py` and a line that loads it when a program carries an agent's mark. The list of agents and the
record of starts are in ~/.local/state/in-the-loop/python-limit. Nothing that already runs is changed, by either command.
"""
from __future__ import annotations

from collections import Counter
import contextlib
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from factory.base import pairing, person
from factory.base.problem import Problem
from . import python_limit_start as start

MODULE = "itl_python_limit"
SOURCE = Path(start.__file__)
NAMES = sorted(name for names in start.MARKS.values() for name in names)
# Only a program with an agent's mark loads the copy. If the copy is gone, as for a moment while `off` runs, nothing happens.
LINE = f"import os; os.environ.keys() & {{*{NAMES}}} and exec('try:\\n import {MODULE} as m\\n m.start()\\nexcept ImportError: pass')\n"
DAY = 86400
OUTSIDE = "outside it: python3 -I, -s or -S, virtual environments, other Python versions, and programs that aren't Python"


def session(work, name):
    """The digest of the conversation that has this name in the journal now, or None."""
    held = work.value("pairs/owner/" + pairing.word(name, "agent name"))[0]
    return held.removeprefix("pairs/session/") if held else None


def put(path: Path, text: str) -> None:
    """The whole file or none of it, also when this is stopped halfway."""
    part = path.with_name(f".{path.name}.new")
    part.write_text(text)
    part.chmod(0o600)
    part.replace(path)


class Switch:
    """The files of the limit under one home folder. Each step leaves a state that `on` and `off` can go on from."""

    def __init__(self, home: Path | None = None):
        self.home = Path(home or Path.home())
        self.site = self.home / ".local/lib/python{}.{}/site-packages".format(*sys.version_info)
        self.folder = self.home / ".local/state/in-the-loop/python-limit"
        self.line, self.module = self.site / f"{MODULE}.pth", self.site / f"{MODULE}.py"
        self.list, self.made = self.folder / "agents", self.folder / "made"

    def agents(self) -> dict[str, tuple[str, int]]:
        """{name: digest of its conversation, and since when}"""
        with contextlib.suppress(FileNotFoundError):
            return {name: (digest, int(since)) for digest, name, since in map(str.split, self.list.read_text().splitlines())}
        return {}

    def write(self, agents: dict[str, tuple[str, int]]) -> None:
        put(self.list, "".join(f"{digest} {name} {since}\n" for name, (digest, since) in sorted(agents.items())))

    def ours(self) -> list[str]:
        """The folders that `on` had to make, deepest first."""
        return sorted(self.made.read_text().splitlines(), key=len, reverse=True) if self.made.is_file() else []

    def installed(self) -> str:
        """`no`, `yes`, or `older` when the copy is of another version than this checkout's."""
        if not self.line.is_file() or not self.module.is_file():
            return "no"
        return "yes" if (self.line.read_text(), self.module.read_text()) == (LINE, SOURCE.read_text()) else "older"

    @contextlib.contextmanager
    def alone(self):
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        folder = os.open(self.folder, os.O_RDONLY)
        try:
            fcntl.flock(folder, fcntl.LOCK_EX)
            yield
        finally:
            os.close(folder)

    def copy(self, text: str) -> None:
        put(self.module, text)
        self.forget()  # Python would keep using the bytecode of a version with the same size and time

    def forget(self) -> None:
        for path in self.site.glob(f"__pycache__/{MODULE}.*.pyc"):
            path.unlink(missing_ok=True)

    def on(self, name: str, digest: str) -> None:
        with self.alone():
            missing = [str(folder) for folder in (self.site, self.site.parent, self.site.parent.parent) if not folder.exists()]
            if missing:  # Said before they are there, so that `off` finds them after a crash too.
                put(self.made, "\n".join(dict.fromkeys([*missing, *self.ours()])) + "\n")
                self.site.mkdir(mode=0o755, parents=True)
            self.copy(SOURCE.read_text())
            self.write({**{n: row for n, row in self.agents().items() if row[0] != digest}, name: (digest, int(time.time()))})
            put(self.line, LINE)  # last: from here on it counts

    def off(self, name: str) -> bool:
        """Take this agent off the list, and with the last one every file. False if it wasn't on the list."""
        with self.alone():
            agents = self.agents()
            known = agents.pop(name, None) is not None
            if agents:
                self.write(agents)
                return known
            self.line.unlink(missing_ok=True)  # first: a line without its module would complain at every start
            self.module.unlink(missing_ok=True)
            self.forget()
            for path in (*self.site.glob(f".{MODULE}.*.new"),
                         self.list, self.folder / "warned", *self.folder.glob(".*.new")):
                path.unlink(missing_ok=True)
            for folder in (self.site / "__pycache__", *self.ours()):
                with contextlib.suppress(OSError):  # somebody else has put something there
                    os.rmdir(folder)
            self.made.unlink(missing_ok=True)
            return known

    def starts(self, since: float) -> list[dict]:
        """What each start of a listed agent came to, oldest first."""
        found = []
        for name in ("starts.old", "starts"):
            with contextlib.suppress(FileNotFoundError):
                for line in (self.folder / name).read_text().splitlines():
                    at, digest, code, unit, spent = line.split()
                    if int(at) >= since:
                        found.append({"at": int(at), "digest": digest, "code": None if code == "None" else int(code), "unit": unit, "ms": int(spent)})
        return found


# What runs now. Reading only.


def clients(home: Path) -> dict[str, tuple[str, int]]:
    """{digest of a conversation: its client and process}, for every client of this user that runs now."""
    found = {}
    for folder in Path("/proc").iterdir():
        if folder.name.isdigit():
            with contextlib.suppress(OSError, ValueError, KeyError):
                pid = int(folder.name)
                if folder.stat().st_uid == os.getuid() and (client := start.name_of(pid)) in start.MARKS:
                    found.update({start.digest(client, word): (client, pid) for word in start.conversations(client, pid, home)})
    return found


def without(digest: str, client: str, pid: int) -> int:
    """How many Python programs that carry this conversation's mark are in the scope of its client, so without a limit."""
    count = 0
    for other in start.read("/sys/fs/cgroup" + start.group(pid), "cgroup.procs").split():
        with contextlib.suppress(OSError, ValueError):
            if os.path.basename(os.readlink(f"/proc/{other}/exe")).startswith("python"):
                word = start.said(client, start.environment_of(other))
                count += bool(word) and start.digest(client, word) == digest
    return count


def scopes() -> dict[str, int]:
    """{unit of a limited script that runs now: bytes it uses}"""
    slice_ = Path("/sys/fs/cgroup/user.slice/user-{0}.slice/user@{0}.service/app.slice".format(os.getuid()))
    found = {}
    for folder in slice_.glob(start.UNIT + "*.scope"):
        with contextlib.suppress(OSError):
            found[folder.name] = int((folder / "memory.current").read_text())
    return found


def stopped(since: float) -> set[str] | None:
    """The units that ran into their limit, by the user's systemd. None if its journal can't be read."""
    asked = subprocess.run(["journalctl", "--user", "--since", f"@{int(since)}", "-o", "cat", "--grep", start.UNIT + ".*oom-kill"],
                           capture_output=True, text=True)
    return set(re.findall(re.escape(start.UNIT) + r"[0-9a-f]+\.scope", asked.stdout)) if asked.returncode in (0, 1) else None


def loads(home: Path) -> bool:
    """Whether a new Python of this account loads the copy. The mark is made up, so that nothing else happens."""
    asked = subprocess.run(["/usr/bin/python3", "-c", f"import sys; print({MODULE!r} in sys.modules)"], cwd="/", capture_output=True, text=True,
                           env={"HOME": str(home), "PATH": "/usr/bin:/bin", NAMES[0]: "nobody"})
    return asked.stdout.strip() == "True"


def look(switch: Switch, now: float, known) -> dict:
    """Everything the report says. KNOWN gives the digest that the journal has for a name now."""
    ran, live, running, killed = switch.starts(now - DAY), clients(switch.home), scopes(), stopped(now - DAY)
    agents = []
    for name, (digest, since) in sorted(switch.agents().items()):
        mine = [row for row in ran if row["digest"] == digest and row["at"] >= since]
        units = {row["unit"] for row in mine}
        agents.append({
            "name": name, "since": since, "sameConversation": known(name) == digest, "client": live[digest][0] if digest in live else None,
            "limited": sum(row["code"] == start.LIMITED for row in mine), "lastLimited": max((r["at"] for r in mine if r["code"] == start.LIMITED), default=None),
            "notConfirmed": dict(Counter(start.WHY.get(r["code"], "the helper failed") for r in mine if r["code"] not in (start.LIMITED, start.NOT_ITS_OWN))),
            "last": next(("limited" if r["code"] == start.LIMITED else "without" for r in reversed(mine) if r["code"] != start.NOT_ITS_OWN), None),
            "milliseconds": sorted(r["ms"] for r in mine if r["code"] == start.LIMITED),
            "stopped": None if killed is None else len(killed & units), "now": sorted(running[u] for u in units & running.keys()),
            "withoutNow": without(digest, *live[digest]) if digest in live else 0})
    installed = switch.installed()
    return {"installed": installed, "loads": installed != "no" and loads(switch.home), "agents": agents}


def ago(seconds: float) -> str:
    return next(f"{int(seconds // size)} {unit}" for size, unit in ((3600, "h"), (60, "min"), (1, "s")) if seconds >= size or size == 1)


def state(row: dict, seen: dict) -> str:
    """One word for the user, then why. `protected` needs a script that really got its limit, and nothing that speaks against it."""
    if seen["installed"] == "no" or not seen["loads"]:
        return "NOT PROTECTED: new Python programs don't load the limit"
    if not row["sameConversation"]:
        return "NOT PROTECTED: it has another conversation now. Switch it on again"
    if row["last"] is None:
        return "on, not proven yet: it has started no Python script since"
    if row["last"] != "limited":
        return "NOT CONFIRMED: its last script ran without a limit"
    return "protected"


def report(seen: dict, now: float) -> list[str]:
    if not seen["agents"]:
        return ["The memory limit is off for every agent." + ("" if seen["installed"] == "no" else " Its files are still there: switch any name off to remove them.")]
    lines = [f"Memory limit for agents' own Python scripts: {start.LIMIT >> 30} GiB for each with all it starts, no swap"]
    if seen["installed"] == "older":
        lines.append("The installed copy is not this checkout's version. Switching an agent on again renews it.")
    for row in seen["agents"]:
        lines.append(f"{row['name']}  {state(row, seen)}" + ("" if row["client"] else "  (not running now)"))
        said = [f"{'24 hours' if now - row['since'] > DAY else 'since ' + ago(now - row['since'])}: {row['limited']} with the limit" + (f", the last {ago(now - row['lastLimited'])} ago" if row["lastLimited"] else "")]
        said += [f"{n} without: {why}" for why, n in row["notConfirmed"].items()]
        said.append("stopped at the limit: " + ("unknown" if row["stopped"] is None else str(row["stopped"])))
        lines.append("    " + "; ".join(said))
        most = f", the largest {row['now'][-1] / (1 << 30):.1f} GiB" if row["now"] else ""
        lines.append(f"    now: {len(row['now'])} with the limit{most}; {row['withoutNow']} Python programs without")
    return [*lines, OUTSIDE]


def main(words: list[str], switch: Switch | None = None, work=None) -> list[str]:
    if len(words) != 2 or words[0] not in ("on", "off"):
        raise Problem("say on NAME or off NAME, with the agent's name in factory pairs")
    if not (person.at_terminal() and person.actor() == {"kind": "person", "known": "terminal"}):
        raise Problem("only a person switches this, in their own terminal")
    switch, (what, name) = switch or Switch(), words
    if what == "off":
        known = switch.off(pairing.word(name, "agent name"))
        left = ", ".join(sorted(switch.agents()))
        return [f"{name}: the memory limit is off for new scripts." if known else f"{name} was not on the list.",
                f"Still on for {left}." if left else "It is off for every agent, and its files are removed.",
                "Scripts that already run keep the limit they started with."]
    from engine.python import itl_work
    try:
        work = work or itl_work.Work(Path(__file__).resolve().parents[2])
        digest, row = session(work, name), work.value(pairing.active(name))[0]
        role = row and pairing.event(work, row, "PairAssigned")["data"]["role"]
    except itl_work.WorkError as problem:
        raise Problem(f"the journal of factory pairs can't be read, so nothing is changed: {problem}") from None
    if not digest:
        raise Problem(f"factory pairs knows no agent called {name}")
    if role == "watcher":
        raise Problem("the watcher's window runs the job queue, which must have no limit of this kind")
    subprocess.run(["/usr/bin/python3", "-ISc", "import sys; sys.path.append('/usr/lib/python3/dist-packages'); import dbus"],
                   check=True, capture_output=True)
    switch.on(name, digest)
    if not loads(switch.home):
        switch.off(name)
        raise Problem("a new Python doesn't load the limit, so it was taken back. Nothing is changed")
    return [f"{name}: the memory limit is on for each Python script it starts from now on." + ("" if digest in clients(switch.home) else " It isn't running now."),
            "What already runs is unchanged. After its next script, python3 factory memory-limit shows whether it worked.",
            f"To take it back: python3 -m factory.services.python_limit off {name}"]


if __name__ == "__main__":
    try:
        print("\n".join(main(sys.argv[1:])))
    except (Problem, OSError, subprocess.CalledProcessError) as problem:
        sys.exit(f"memory limit: {problem}")
