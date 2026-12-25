"""Measure the memory limit for agents' own Python scripts (VF-152): how much memory they use, and how many start without it.

    python3 -m factory.services.python_limit_measure [MINUTES]

An agent runs it in the background and measures its own scripts. It sees nobody else's: it reads only what runs in the window
of the agent that started it, and refuses on a service that several conversations share. It changes nothing and keeps nothing.

Three sources, so that a script that never asked for its limit is found too:
- the record that the limit keeps of each script that asked;
- a look into the window every 20 ms, for Python programs that started there and never asked;
- the peak that systemd writes down when a script's scope ends. It does so above 64 MiB or a second of CPU time, also for a
  script that was killed. Files that a script reads count in it, though the kernel can drop them. So the script's own memory
  is read as well, every 0.2 s.
"""
from __future__ import annotations

from collections import Counter
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

from factory.base.problem import Problem
from . import python_limit as limit, python_limit_start as start

SECOND, MIB = limit.SECOND, 1 << 20
LOOK, SAMPLE = .02, .2
HELPER = 4 * SECOND  # the helper ends after 3 s at the latest
CGROUPS = "/sys/fs/cgroup"
PYTHON = "python{}.{}".format(*sys.version_info)  # the version whose folder has the copy
ENDED, STOPPED = "ae8f7b866b0347b9af31fe1c80b127c0", "d9b373ed55a64feb8242e02dbe79a49c"  # systemd's messages: what a unit used, and why it failed
BANDS = [(64 * MIB, "64 MiB"), (256 * MIB, "256 MiB"), (1 << 30, "1 GiB"), (4 << 30, "4 GiB"), (8 << 30, "8 GiB"), (start.LIMIT, "16 GiB")]
ON_PURPOSE = "left alone on purpose"


def own_client(home: Path, environment) -> tuple[str, str, int]:
    """The conversation that runs this, its client and the client's process. Only what is above this process is looked at."""
    pid = os.getppid()
    while pid > 1 and start.name_of(pid) not in start.MARKS:
        pid = start.stat(pid)[0]
    client = start.name_of(pid) if pid > 1 else ""
    word = client and start.said(client, environment)
    if not word:
        raise Problem("no agent started this, so there is nothing to measure")
    if start.conversations(client, pid, home) != {word}:
        raise Problem("this agent's service has other conversations too, and their programs can't be told apart without reading them")
    return start.digest(client, word), client, pid


def options(call: list[str]) -> set[str]:
    """The single letters among Python's own options."""
    letters, call = set(), call[1:]
    while call and call[0].startswith("-") and call[0] != "-":
        word = call.pop(0)
        if word in ("-W", "-X", "--check-hash-based-pycs"):
            del call[:1]
        elif not word.startswith(("--", "-W", "-X")):
            own = word[1:].partition("c")[0].partition("m")[0]
            letters |= set(own)
            if own != word[1:]:
                break  # what follows belongs to the program
    return letters


def skips(pid: int, environment: dict, home: Path) -> str | None:
    """Why this Python program never asks for a limit. None if it should have asked."""
    call = start.words(pid, "cmdline")
    if os.path.basename(os.readlink(f"/proc/{pid}/exe")) != PYTHON:
        return "another Python version"
    if {"I", "s", "S"} & options(call):
        return "python3 -I, -s or -S"
    found = shutil.which(call[0], path=environment.get("PATH")) or call[0]
    near = Path(f"/proc/{pid}/cwd", found).parent
    for made in (near / "pyvenv.cfg", near.parent / "pyvenv.cfg"):
        if made.exists() and "include-system-site-packages = true" not in made.read_text():
            return "a virtual environment"
    if environment.get("PYTHONNOUSERSITE") or environment.get("PYTHONUSERBASE") or os.path.realpath(environment.get("HOME", "")) != str(home):
        return "another home folder, or Python's user folder switched off"
    top, up = pid, start.stat(pid)[0]
    while up > 1 and start.name_of(up) not in start.MARKS:
        top, up = up, start.stat(up)[0]
    # As `start.verdict` has it: Claude names itself to each command, and not to a tool server that it keeps.
    server = up > 1 and start.name_of(up) == "claude" and "CLAUDE_PID" not in start.environment_of(top)
    return ON_PURPOSE if server or start.managed(pid, environment) else None


class Watch:
    """What one agent starts from now on."""

    def __init__(self, switch: limit.Switch, digest: str, client: str, pid: int):
        self.switch, self.digest, self.client = switch, digest, client
        self.window = start.group(pid)
        self.here: dict[int, dict | None] = {}  # what runs in the window and has been judged
        self.starts: list[dict] = []
        self.own: dict[str, int] = {}  # {unit: the most memory of its own that was seen}
        self.gone = {"-"}
        self.gaps: list[float] = []
        self.kept, self.rows = None, []
        self.since = time.time_ns()
        self.look(counts=False)

    def judge(self, pid: int, counts: bool) -> dict | None:
        """One more program in the window. LookupError: nothing is known yet, look again. None: it is no start to count."""
        if not os.path.basename(os.readlink(f"/proc/{pid}/exe")).startswith("python"):
            raise LookupError  # a shell can still turn into a Python
        call, above = start.words(pid, "cmdline"), start.stat(pid)[0]
        if above in self.here and start.words(above, "cmdline") == call:
            raise LookupError  # a copy of a Python that runs. It can still turn into another program
        if call[1:2] == ["-ISB"] and f"import {limit.MODULE} as m" in call[-1]:
            return None  # the helper
        environment = start.environment_of(pid)
        word = start.said(self.client, environment)
        if word and start.digest(self.client, word) != self.digest:
            return None  # another agent's that runs in this window
        if self.digest in environment.get(start.DECIDED, "").split(","):
            return None  # started by a script that asked in vain. That one counts
        return {"at": time.time_ns(), "counts": counts, "why": skips(pid, environment, self.switch.home) if word else "without the agent's mark"}

    def look(self, counts: bool = True) -> None:
        now = set(map(int, start.read(CGROUPS + self.window, "cgroup.procs").split()))
        self.here = {pid: one for pid, one in self.here.items() if pid in now}
        for pid in sorted(now - self.here.keys()):  # a parent before its child
            try:
                self.here[pid] = one = self.judge(pid, counts)
            except (OSError, ValueError, LookupError):
                continue  # it has ended, or it is asked again
            if one:
                self.starts.append(one)

    def asked(self) -> list[dict]:
        """The scripts of this agent that have asked for a limit, by the limit's own record."""
        try:
            kept = os.stat(self.switch.folder / "starts")
        except FileNotFoundError:
            return self.rows
        if self.kept != (kept.st_ino, kept.st_size):
            self.kept = kept.st_ino, kept.st_size
            self.rows = [{**row, "began": row["at"] - row["ms"] * 10 ** 6} for row in self.switch.starts(self.since) if row["digest"] == self.digest]
        return self.rows

    def sample(self) -> None:
        for unit in {row["unit"] for row in self.asked()} - self.gone:
            try:
                has = dict(line.split() for line in (limit.SCOPES / unit / "memory.stat").read_text().splitlines())
            except OSError:  # it has ended
                self.gone.add(unit)
                continue
            self.own[unit] = max(self.own.get(unit, 0), sum(int(has[name]) for name in ("anon", "shmem", "kernel")) - int(has["slab_reclaimable"]))

    def run(self, seconds: float, stop=lambda: False) -> None:
        end, last, sampled = time.monotonic() + seconds, time.monotonic(), 0.
        while time.monotonic() < end and not stop():
            time.sleep(LOOK)
            self.look()
            now = time.monotonic()
            self.gaps.append(now - last)
            last = now
            if now - sampled >= SAMPLE:
                self.sample()
                sampled = now

    def result(self) -> dict:
        until = time.time_ns()
        if any(one["why"] is None and until - one["at"] < HELPER for one in self.starts):
            time.sleep(HELPER / SECOND)  # the last ones may still be asking
        rows = self.asked()
        silent, unseen = pair([one for one in self.starts if one["why"] is None], rows)
        counted = [row for row in rows if self.since < row["began"] <= until]
        got = [row for row in counted if row["code"] in (start.LIMITED, start.NO_ORDER)]
        units = [row["unit"] for row in got]
        runs = {unit for unit in units if (limit.SCOPES / unit).exists()}
        peaks, stopped = ended(units, self.since)
        done = [unit for unit in units if unit not in runs]
        why = Counter(one["why"] for one in self.starts if one["counts"] and one["why"])
        return {
            "minutes": (until - self.since) / SECOND / 60, "gap": sorted(self.gaps), "with": len(got), "alone": why.pop(ON_PURPOSE, 0),
            "without": dict(Counter(start.WHY.get(row["code"], "the helper failed") for row in counted if row not in got)), "skipped": dict(why),
            "silent": len([one for one in silent if one["counts"]]), "unseen": len([row for row in unseen if row in counted]),
            "running": len(runs), "ended": len(done), "peaks": None if peaks is None else [peaks.get(unit) for unit in done],
            "own": [self.own.get(unit) for unit in done], "stopped": None if stopped is None else len(stopped & set(units))}


def pair(seen: list[dict], rows: list[dict], slack: int = SECOND) -> tuple[list[dict], list[dict]]:
    """Which starts have no line in the record, and which lines belong to no start that was seen. Both by time, first come first."""
    seen, rows = sorted(seen, key=lambda one: one["at"]), sorted(rows, key=lambda row: row["began"])
    silent, unseen = [], []
    while seen and rows:
        apart = seen[0]["at"] - rows[0]["began"]
        if apart > slack:
            unseen.append(rows.pop(0))
        elif apart < -slack:
            silent.append(seen.pop(0))
        else:
            seen.pop(0), rows.pop(0)
    return silent + seen, unseen + rows


def ended(units: list[str], since: int) -> tuple[dict[str, int] | None, set[str] | None]:
    """What systemd wrote down of these units: {unit: peak in bytes}, and the units that ran into their limit. None if it can't be read."""
    peaks, stopped = {}, set()
    for i in range(0, len(units), 500):
        asked = subprocess.run(["journalctl", "--user", "--since", f"@{since // SECOND}", "-o", "json", f"MESSAGE_ID={ENDED}", f"MESSAGE_ID={STOPPED}",
                                *(f"USER_UNIT={unit}" for unit in units[i:i + 500])], capture_output=True, text=True)
        if asked.returncode not in (0, 1) or asked.returncode and asked.stderr.strip():
            return None, None
        for line in map(json.loads, asked.stdout.splitlines()):
            if "MEMORY_PEAK" in line:
                peaks[line["USER_UNIT"]] = int(line["MEMORY_PEAK"])
            elif line.get("UNIT_RESULT") == "oom-kill":
                stopped.add(line["USER_UNIT"])
    return peaks, stopped


def size(amount: int) -> str:
    return f"{amount / (1 << 30):.1f} GiB" if amount >= 1 << 30 else f"{amount / MIB:.0f} MiB"


def bands(amounts: list[int | None]) -> str:
    """How many are in each band, from the smallest up, and the largest. None stands for a peak below what systemd writes down."""
    found = Counter(next((name for top, name in BANDS if (amount or 0) <= top), "more") for amount in amounts)
    known = max((amount for amount in amounts if amount is not None), default=None)
    return ", ".join(f"{found[name]} up to {name}" for _, name in BANDS if found[name]) + (f". The largest {size(known)}" if known else "")


def report(got: dict) -> list[str]:
    missed = sum(got["without"].values()) + sum(got["skipped"].values()) + got["silent"]
    every = got["with"] + missed
    lines = [f"{got['minutes']:.0f} minutes, {every} Python programs that this agent started itself",
             f"  {got['with']} got the limit",
             f"  {missed} did not" + (f" ({100 * missed / every:.0f} %)" if every else "")]
    lines += [f"    {n} asked in vain: {why}" for why, n in sorted(got["without"].items())]
    lines += [f"    {n} never asked: {why}" for why, n in sorted(got["skipped"].items())]
    lines += [f"    {got['silent']} never asked, and nobody knows why"] if got["silent"] else []
    lines += [f"  beside them {got['alone']} {ON_PURPOSE}: the job runner, services and tool servers"] if got["alone"] else []
    if got["gap"]:
        lines.append(f"  looked every {1000 * got['gap'][len(got['gap']) // 2]:.0f} ms, once only after {1000 * got['gap'][-1]:.0f} ms. A program that was shorter can be missing")
    lines += [f"  {got['unseen']} that asked were not seen in the window, so others can have been missed too"] if got["unseen"] else []
    lines.append(f"Memory of the {got['ended']} with the limit that have ended" + (f" ({got['running']} still run)" if got["running"] else ""))
    if got["peaks"] is None:
        return [*lines, "  unknown: systemd's journal can't be read"]
    peaks = got["peaks"]
    if peaks:
        # A script without a sample was too short for one. It can't have had more than its peak.
        lines += [f"  with the files they read: {bands(peaks)}",
                  f"  without them:             {bands([peak if mine is None else mine for mine, peak in zip(got['own'], peaks)])}"]
        short = sum(mine is None and peak is not None for mine, peak in zip(got["own"], peaks))
        lines += [f"  {short} were too short to look at. They count with their files in both lines"] if short else []
    return [*lines, f"  stopped at the limit: {got['stopped']}"]


def main(words: list[str]) -> list[str]:
    if len(words) > 1 or words and not words[0].isdigit():
        raise Problem("usage: python3 -m factory.services.python_limit_measure [MINUTES]")
    switch = limit.Switch()
    digest, client, pid = own_client(switch.home, os.environ)
    if digest not in {row[0] for row in switch.agents().values()}:
        raise Problem("the memory limit isn't switched on for this conversation. Only a person switches it on: python3 factory memory-limit")
    asked_to_stop = []
    for number in (signal.SIGTERM, signal.SIGINT):
        signal.signal(number, lambda *_: asked_to_stop.append(1))  # then it says what it has so far
    watch = Watch(switch, digest, client, pid)
    watch.run(60 * int(words[0] if words else 60), lambda: bool(asked_to_stop))
    return report(watch.result())


if __name__ == "__main__":
    try:
        print("\n".join(main(sys.argv[1:])))
    except Problem as problem:
        sys.exit(str(problem))
