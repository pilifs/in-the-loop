"""Switch the memory limit for an agent's own Python scripts on and off, and say what it really protects (VF-152).

    python3 -m factory.services.python_limit on NAME     only a person, in their own terminal
    python3 -m factory.services.python_limit off NAME

NAME is the agent's name in `factory pairs`, whose journal knows its conversation. Two files go into Python's user site: a
copy of `python_limit_start.py` and a line that loads it when a program carries an agent's mark. The list of agents and the
record of starts are in ~/.local/state/in-the-loop/python-limit. Nothing that already runs is changed, by either command.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import contextlib
import fcntl
import hashlib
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
SECOND = 10 ** 9  # times are kept in nanoseconds: switching off and on again takes less than a second
OUTSIDE = "outside it: python3 -I, -s or -S, virtual environments, other Python versions, and programs that aren't Python"


def identity(work, name: str) -> dict:
    """What the journal says of this agent now: the digest of its conversation if both directions agree, and the role of an open round."""
    owner, active = (work.value(key)[0] for key in ("pairs/owner/" + pairing.word(name, "agent name"), pairing.active(name)))
    digest = owner.removeprefix("pairs/session/") if owner and work.value(owner)[0] == name else None
    return {"digest": digest, "role": pairing.event(work, active, "PairAssigned")["data"]["role"] if active else None}


def digest_of(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


class Switch:
    """The files of the limit under one home folder. Each step leaves a state that `on` and `off` can go on from.

    What goes into Python's folder is written down first, in `made`: the folders that weren't there and the digest of each file.
    Only a file with such a digest is ever replaced or removed. Whatever somebody else has put or changed there stays."""

    def __init__(self, home: Path | None = None):
        self.home = Path(home or Path.home()).resolve()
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
        self.put(self.list, "".join(f"{digest} {name} {since}\n" for name, (digest, since) in sorted(agents.items())))

    def receipt(self) -> dict:
        return json.loads(self.made.read_text()) if self.made.is_file() else {"folders": [], "digests": []}

    def put(self, path: Path, text: str) -> None:
        """The whole file or none of it, also when this is stopped halfway. The half stays in our own folder."""
        part = self.folder / "part"
        part.write_text(text)
        part.chmod(0o600)
        part.replace(path)

    def owned(self, path: Path) -> bool:
        """Whether this file is ours, unchanged."""
        return path.is_file() and not path.is_symlink() and digest_of(path.read_text(errors="replace")) in self.receipt()["digests"]

    def installed(self) -> str:
        """`no`, `yes`, or `older` when the copy is of another version than this checkout's."""
        if not self.owned(self.line) or not self.owned(self.module):
            return "no"
        return "yes" if (self.line.read_text(), self.module.read_text()) == (LINE, SOURCE.read_text()) else "older"

    @contextlib.contextmanager
    def alone(self):
        for folder in (self.site, self.folder):
            # Also when it isn't there yet: a folder above it can be a link, and then `off` would not find what `on` made.
            if folder.resolve() != folder or folder.exists() and (not folder.is_dir() or folder.stat().st_uid != os.getuid()):
                raise Problem(f"{folder} is behind a link or belongs to somebody else. Nothing is changed")
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        folder = os.open(self.folder, os.O_RDONLY)
        try:
            fcntl.flock(folder, fcntl.LOCK_EX)
            yield
        finally:
            os.close(folder)

    def copy(self, text: str) -> None:
        """Install this text as the module. Python would keep using the bytecode of a version with the same size and time."""
        made = self.receipt()
        self.put(self.made, json.dumps({**made, "digests": sorted({*made["digests"], digest_of(LINE), digest_of(text)})}) + "\n")
        self.put(self.module, text)
        self.forget()

    def forget(self) -> None:
        for path in self.site.glob(f"__pycache__/{MODULE}.*.pyc"):
            path.unlink(missing_ok=True)

    def on(self, name: str, digest: str) -> None:
        with self.alone():
            for path in (self.module, self.line):
                if os.path.lexists(path) and not self.owned(path):
                    raise Problem(f"{path} is there already and is not from this command. Nothing is changed")
            made = self.receipt()
            folders = [str(f) for f in (self.site / "__pycache__", self.site, self.site.parent, self.site.parent.parent) if not f.exists()]
            self.put(self.made, json.dumps({**made, "folders": sorted({*made["folders"], *folders}, key=len, reverse=True)}) + "\n")
            self.site.mkdir(mode=0o755, parents=True, exist_ok=True)
            self.copy(SOURCE.read_text())
            self.write({**{n: row for n, row in self.agents().items() if row[0] != digest}, name: (digest, time.time_ns())})
            self.put(self.line, LINE)  # last: from here on it counts

    def off(self, name: str) -> tuple[bool, list[str]]:
        """Take this agent off the list, and with the last one every file of ours. Whether it was on the list, and what had to stay."""
        if not self.folder.exists():
            return False, []
        with self.alone():
            agents = self.agents()
            known = agents.pop(name, None) is not None
            if agents:
                if known:
                    self.write(agents)
                return known, []
            if not self.made.is_file():  # nothing was installed yet
                (self.folder / "part").unlink(missing_ok=True)
                return known, []
            stay = []
            for path in (self.line, self.module):  # the line first, so that no Python looks for a copy that is gone
                if self.owned(path):
                    path.unlink()
                elif os.path.lexists(path):
                    stay.append(str(path))
            if str(self.module) not in stay:
                self.forget()
            for path in (self.list, self.folder / "warned", self.folder / "part"):
                path.unlink(missing_ok=True)
            for folder in self.receipt()["folders"]:
                with contextlib.suppress(OSError):  # somebody else has put something there
                    os.rmdir(folder)
            self.made.unlink()
            return known, stay

    def starts(self, since: int) -> list[dict]:
        """What each start of a listed agent came to, oldest first."""
        found = []
        for name in ("starts.old", "starts"):
            with contextlib.suppress(FileNotFoundError):
                for line in (self.folder / name).read_text().splitlines():
                    at, digest, code, unit, spent = line.split()
                    if int(at) > since:
                        found.append({"at": int(at), "digest": digest, "code": None if code == "None" else int(code), "unit": unit, "ms": int(spent)})
        return found


# What runs now. Reading only.


def processes() -> list[int]:
    return [int(folder.name) for folder in Path("/proc").iterdir() if folder.name.isdigit()]


def clients(home: Path, wanted) -> dict[str, tuple[str, int, int]]:
    """{digest: client, process and when it started} for each wanted conversation that a client of this user has open now."""
    found = {}
    for pid in processes():
        with contextlib.suppress(OSError, ValueError, KeyError):
            if os.stat(f"/proc/{pid}").st_uid == os.getuid() and (client := start.name_of(pid)) in start.MARKS:
                if held := wanted & {start.digest(client, word) for word in start.conversations(client, pid, home)}:
                    found.update(dict.fromkeys(held, (client, pid, began(pid))))
    return found


def without(scope: str, wanted: dict[str, str]) -> dict[str, tuple[str, int | None]]:
    """Check one client scope once. A mark identifies a match. An unread entry could belong to any conversation."""
    try:
        others = start.read("/sys/fs/cgroup" + scope, "cgroup.procs").split()
    except (OSError, ValueError):
        return dict.fromkeys(wanted, ("unreadable", None))
    counts = Counter()
    kinds, incomplete = set(wanted.values()), set()
    for other in others:
        try:
            if not os.path.basename(os.readlink(f"/proc/{other}/exe")).startswith("python"):
                continue
            environment = start.environment_of(other)
        except (OSError, ValueError):
            incomplete.update(kinds)
            continue
        for client in kinds:
            try:
                if (word := start.said(client, environment)) and (digest := start.digest(client, word)) in wanted:
                    counts[digest] += 1
            except ValueError:  # a mark that can't be decoded only affects this kind of client
                incomplete.add(client)
    # A partial count is a lower bound. Without a match we have no number to give.
    return {digest: ("incomplete", counts[digest] or None) if client in incomplete else ("complete", counts[digest])
            for digest, client in wanted.items()}


def client_scopes(live: dict) -> dict[str, tuple[str, int | None]]:
    """Conversations can share a client, and clients can share a scope. Keep failures local to the read that failed."""
    by_pid, by_scope = defaultdict(dict), defaultdict(dict)
    for digest, (client, pid, _) in live.items():
        by_pid[pid][digest] = client
    found = {}
    for pid, wanted in by_pid.items():
        try:
            scope = start.group(pid)
        except (OSError, ValueError):
            scope = ""
        if scope.startswith("/"):
            by_scope[scope].update(wanted)
        else:
            found.update(dict.fromkeys(wanted, ("unreadable", None)))
    for scope, wanted in by_scope.items():
        found.update(without(scope, wanted))
    return found


SCOPES = Path("/sys/fs/cgroup/user.slice/user-{0}.slice/user@{0}.service/app.slice".format(os.getuid()))


def scopes() -> dict[str, int]:
    """{unit of a limited script that runs now: bytes it uses}"""
    found = {}
    for folder in SCOPES.glob(start.UNIT + "*.scope"):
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


def began(pid: int) -> int:
    """When this process started, in nanoseconds since 1970."""
    booted = next(int(line.split()[1]) for line in start.read("/proc/stat").splitlines() if line.startswith("btime"))
    return (booted * os.sysconf("SC_CLK_TCK") + int(start.stat(pid)[1])) * SECOND // os.sysconf("SC_CLK_TCK")


def look(switch: Switch, now: int, known) -> dict:
    """Everything the report says. KNOWN gives what the journal says of a name now (`identity`)."""
    day = now - DAY * SECOND
    listed = sorted(switch.agents().items())
    if not listed:  # then there is nothing to look for among the programs that run
        return {"installed": switch.installed(), "agents": []}
    ran, live, running, killed = switch.starts(day), clients(switch.home, {digest for _, (digest, _) in listed}), scopes(), stopped(day // SECOND)
    checks = client_scopes(live)
    agents = []
    for name, (digest, since) in listed:
        mine = [row for row in ran if row["digest"] == digest and row["at"] > since]
        units, got = {row["unit"] for row in mine}, [row for row in mine if row["code"] in (start.LIMITED, start.NO_ORDER)]
        client, _, there = live.get(digest, (None, None, 0))
        # An earlier success says nothing of a client that has started since. The kernel's start time can be off by a second or so.
        fresh = [row for row in mine if client and row["at"] > there + 2 * SECOND]
        check, count = checks[digest] if client else ("noClient", None)
        says = known(name)
        agents.append({
            "name": name, "since": since, "sameConversation": says["digest"] == digest, "role": says["role"], "client": client,
            "limited": len(got), "lastLimited": max((row["at"] for row in got), default=None), "last": fresh and ("limited" if fresh[-1]["code"] in (start.LIMITED, start.NO_ORDER) else "without") or None,
            "notConfirmed": dict(Counter(start.WHY.get(row["code"], "the helper failed") for row in mine if row["code"] not in (start.LIMITED, start.NO_ORDER))),
            "withoutOrder": sum(row["code"] == start.NO_ORDER for row in mine), "milliseconds": sorted(row["ms"] for row in got),
            "stopped": None if killed is None else len(killed & units), "now": sorted(running[u] for u in units & running.keys()),
            "scopeCheck": check, "withoutNow": count})
    installed = switch.installed()
    return {"installed": installed, "loads": installed != "no" and loads(switch.home), "agents": agents}


def ago(seconds: float) -> str:
    return next(f"{int(seconds // size)} {unit}" for size, unit in ((3600, "h"), (60, "min"), (1, "s")) if seconds >= size or size == 1)


def state(row: dict, seen: dict) -> str:
    """The last qualifying start on record. Never extend that evidence to all launches."""
    if seen["installed"] == "no" or not seen["loads"]:
        return "NOT PROTECTED: new Python programs don't load the limit"
    if row["role"] == "watcher":
        return "NOT RIGHT: it is the watcher now, whose window runs the job queue. Switch it off"
    if not row["sameConversation"]:
        return "NOT PROTECTED: it has another conversation now. Switch it on again"
    if not row["client"]:
        return "on, no current start verified"
    if row["last"] is None:
        return "not proven yet: no qualifying start on record for this client since enrollment"
    if row["last"] == "without":
        return "NOT CONFIRMED: its last recorded script ran without the limit"
    if seen["installed"] == "older" or row["scopeCheck"] != "complete" or row["withoutNow"] != 0:
        return "last recorded start got the limit"
    return "works: its last script got the limit"


def current(row: dict) -> str:
    """Only a finished check can report that it saw no matches."""
    status, count = row["scopeCheck"], row["withoutNow"]
    if status == "noClient":
        return "not checked (no client found)"
    if status == "unreadable":
        return "count unknown (client scope unreadable)"
    if status == "incomplete":
        amount = "count unknown" if count is None else f"at least {count} seen"
        return f"{amount} (incomplete, unread entries cannot be attributed)"
    return f"{count} seen (check complete)" if count else "none seen (check complete)"


def report(seen: dict, now: int) -> list[str]:
    if not seen["agents"]:
        return ["The memory limit is off for every agent." + ("" if seen["installed"] == "no" else " Its files are still there: switch any name off to remove them.")]
    lines = [f"Memory limit for agents' own Python scripts: {start.LIMIT >> 30} GiB for each with all it starts, no swap"]
    if seen["installed"] == "older":
        lines.append("The installed copy is not this checkout's version. Switching an agent on again renews it.")
    gaps = [row["name"] for row in seen["agents"] if row["scopeCheck"] in ("incomplete", "unreadable")]
    if gaps:
        affected = ", ".join(gaps) if len(gaps) <= 3 else f"{len(gaps)} agents"
        lines.append(f"Client scope check incomplete for {affected}.")
    lines.append("Only recorded starts are known. The client scope check looks for matching Python programs outside this limit.")
    for row in seen["agents"]:
        lines.append(f"{row['name']}  {state(row, seen)}  ·  client scope now: {current(row)}")
        day = now - row["since"] > DAY * SECOND
        said = [f"{'24 hours' if day else 'since ' + ago((now - row['since']) / SECOND)}: {row['limited']} with the limit"
                + (f", the last {ago((now - row['lastLimited']) / SECOND)} ago" if row["lastLimited"] else "")]
        said += [f"{n} without: {why}" for why, n in row["notConfirmed"].items()]
        said += [f"{row['withoutOrder']} with the limit but not their place in the kill order"] if row["withoutOrder"] else []
        said.append("stopped at the limit: " + ("unknown" if row["stopped"] is None else str(row["stopped"])))
        lines.append("    " + "; ".join(said))
        most = f", the largest {row['now'][-1] / (1 << 30):.1f} GiB" if row["now"] else ""
        lines.append(f"    running with this limit in separate scopes: {len(row['now'])} seen{most}")
    return [*lines, OUTSIDE]


def main(words: list[str], switch: Switch | None = None, work=None) -> list[str]:
    if len(words) != 2 or words[0] not in ("on", "off"):
        raise Problem("say on NAME or off NAME, with the agent's name in factory pairs")
    if not (person.at_terminal() and person.actor() == {"kind": "person", "known": "terminal"}):
        raise Problem("only a person switches this, in their own terminal")
    switch, (what, name) = switch or Switch(), words
    if what == "off":
        known, stay = switch.off(pairing.word(name, "agent name"))
        left = ", ".join(sorted(switch.agents()))
        return [f"{name}: the memory limit is off for new scripts." if known else f"{name} was not on the list.",
                f"Still on for {left}." if left else "It is off for every agent, and its files are removed." if not stay else
                "It is off for every agent. Somebody has changed or made these files, so they stay: " + ", ".join(stay),
                "Scripts that already run keep the limit they started with."]
    from engine.python import itl_work
    try:
        work = work or itl_work.Work(Path(__file__).resolve().parents[3])
        says = identity(work, name)
    except itl_work.WorkError as problem:
        raise Problem(f"the journal of factory pairs can't be read, so nothing is changed: {problem}") from None
    if not says["role"] or not says["digest"]:
        raise Problem(f"{name} has no open round in factory pairs, which is how its conversation is known")
    if says["role"] == "watcher":
        raise Problem("the watcher's window runs the job queue, which must have no limit of this kind")
    subprocess.run(["/usr/bin/python3", "-ISc", "import sys; sys.path.append('/usr/lib/python3/dist-packages'); import dbus"],
                   check=True, capture_output=True)
    switch.on(name, says["digest"])
    if not loads(switch.home):
        switch.off(name)
        raise Problem("a new Python doesn't load the limit, so it was taken back. Nothing is changed")
    return [f"{name}: the memory limit is on for each Python script it starts from now on." + ("" if clients(switch.home, {says["digest"]}) else " It isn't running now."),
            "What already runs is unchanged. After its next script, python3 factory memory-limit shows whether it worked.",
            f"To take it back: python3 -m factory.services.python_limit off {name}"]


if __name__ == "__main__":
    try:
        print("\n".join(main(sys.argv[1:])))
    except (Problem, OSError, subprocess.CalledProcessError) as problem:
        sys.exit(f"memory limit: {problem}")
