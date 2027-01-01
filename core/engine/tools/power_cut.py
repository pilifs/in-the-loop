"""Cut the power at every moment of some writes, and see whether `itl` still has all that it confirmed.

    cargo build --release --manifest-path core/engine/Cargo.toml -p itl
    python3 core/engine/tools/power_cut.py core/engine/target/release/itl [SCENARIO ...] [--tries N] [--folder DIR]

Nothing is really switched off. A small library, power_cut.c, writes down each change that the program makes to files.
After each of them this builds disks as a cut could leave them, with everything that was synced and any part of the
rest. On every one, what was confirmed by then must still be there, and `itl` must go on from it without help.
The disks are in memory, or in `--folder`. They go away in the end, and also if you stop this with Ctrl-C or `kill`.
With `--kills` it does all this once more for every change, after which it kills the command and runs it again. What a
killed command leaves is there for the next one to see, but not synced. With `--fails` each sync of a file fails once
instead. Linux then takes the data for saved, so that only writing it again and another sync can save it.

What was not synced can be left in four ways:

- `ordered`: folders keep the order of their changes, as on ext4 and xfs. A write to a file can be cut short.
- `loose`: folders do not even keep the order.
- `zeros`: a file has its new length but zeros at its end. ext4 does this too. It saves a new size at once if the last
  block is long enough (ext4_da_do_write_end), and otherwise once a write is on its way (mpage_map_and_submit_extent).
- `gap`: the zeros are in the block where the write began, and what follows is there.

In all of them, a write that replaces bytes in place can also be there in any of its parts and missing in the others. The
parts have 64 bytes. A real disk writes at least 512 at once, so this is harder on `itl` than any disk.

After a kill or a failed sync a question comes first, and what it says has to be true after the cut as well.
Then the command runs again. With `--leave` neither happens, and the next step comes at once. It may not rely on
anything that the command before left unsaved. Only if a command says that it needs that one, that runs again first.
`needed` counts the disks on which this was so.

Scenarios with a slash are about the journal of one checkout, all others about the one that checkouts share, which is
`itl work`. Prints one JSON object per scenario. Exits with 1 if anything confirmed was `lost`, or if a journal was
`refused`, which means that somebody would have to repair it. `--ignore-syncs` is the control: it acts as if no sync had
done anything, so it has to find losses.
"""
import argparse
import collections
import contextlib
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import pickle
import random
import shutil
import signal
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
from itl_work import ACTIVATE, UNKNOWN, claim, record, settle  # noqa: E402

BLOCK, PART = 4096, 64
KIND = 'schema = "itl-events/v1"\nPiece = { version = 1, role = "input", optional = { names = { list = "name" } } }\n'


class Stopped(Exception):
    """The program refused."""

    def needs(self):
        """Whether it says that an earlier command has to come first."""
        return any(need in str(self) for need in NEEDS)


NEEDS = "`itl work init` finds or creates it", "`itl work upgrade` moves it", "restore a backup with `itl work restore`", "itl: undeclared: ", "see itl history upgrade"


class Place:
    """A repository and a home folder. Everything that the program may change is in `tops`."""

    def __init__(self, base, program):
        self.repository, home, self.program = base / "repository", base / "home", program
        self.tops = [self.repository / ".git", home]
        self.tops[0].mkdir(parents=True)
        (self.tops[0] / "HEAD").touch()
        home.mkdir(mode=0o700)
        (self.repository / ".itl/events").mkdir(parents=True)
        (self.repository / ".itl/events/pieces.toml").write_text(KIND)
        # Neither folder is there yet, so `itl` has to make both last.
        self.environment = {name: value for name, value in os.environ.items() if not name.startswith("ITL_")}
        self.environment["XDG_STATE_HOME"] = str(home / "local/state")
        # How the file `home` of a journal names this repository.
        self.own = (Path(json.loads(self.itl("init"))["path"]) / "home").read_bytes()
        shutil.rmtree(home / "local")
        shutil.rmtree(self.tops[0] / "itl")

    group = ["work"]

    def itl(self, *args, text="", **environment):
        done = subprocess.run([self.program, *self.group, *args], cwd=self.repository, input=text, capture_output=True, text=True,
                              env={**self.environment, **environment})
        if done.returncode:
            raise Stopped(done.stderr.strip())
        return done.stdout

    def events(self, **environment):
        """How many there are. Unlike `init`, a question finds no journal that lost its name."""
        return json.loads(self.itl("status", **environment))["events"]

    def check(self):
        self.itl("audit")


class Checkout(Place):
    """A checkout with a journal of its own. That takes its name from the place, so its disks can be tried only here."""
    group = []

    def __init__(self, base, program):
        self.repository, home, self.program = base / "repository", base / "home", program
        self.repository.mkdir(parents=True)
        home.mkdir(mode=0o700)
        self.tops, self.own = [home], b"never"
        self.environment = {"PATH": os.defpath, "HOME": str(base), "XDG_STATE_HOME": str(home / "local/state"),
                            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        for words in ("init", "-q"), ("-c", "user.name=a", "-c", "user.email=a@example.com", "commit", "-q", "--allow-empty", "-m", "x"):
            subprocess.run(["git", *words], cwd=self.repository, env=self.environment, check=True)

    def events(self, **environment):
        pages = self.itl("events", "changes", "--stream", **environment).splitlines()
        return sum(len(json.loads(page)["events"]) for page in pages)

    def check(self):
        self.itl("replay")


class Step:
    """One command, how to tell later that it was confirmed, and how to finish it after a cut. One that is `built` on what
    an event before it says makes no sense without that."""

    def __init__(self, *args, text="", proof, again=None, built=False):
        self.args, self.text, self.proof, self.built = args, text, proof, built
        self.again = again or (lambda place, **environment: place.itl(*args, text=text, **environment))


def request(id, *changes, built=False):
    text = json.dumps({"id": id, "by": UNKNOWN, "changes": changes})
    return Step("apply", text=text, proof=lambda place: '"repeated":true' in place.itl("apply", text=text), built=built)


def event(id, *consumers):
    return record(id, "Piece", 1, "piece", {"names": ["x" * 40] * 5}, actor=UNKNOWN, inputs=[], consumers=list(consumers))


def named(place):
    return place.events() >= 0


INIT = Step("init", proof=named)
UPDATE = Step("kinds", "update", "--by", "unknown", proof=lambda place: bool(place.itl("kinds", "check")))


def writes():
    """Events, claims and settled work."""
    for n in range(12):
        yield request(f"r{n}", event(f"e{n}", "c"))
        if n % 3 == 0:
            yield request(f"c{n}", claim("c", 600, event=f"e{n}"), built=True)
            yield request(f"s{n}", settle("c", f"e{n}", f"c{n}", "done"), built=True)


def started(place, events):
    for step in (INIT, UPDATE, *(request(f"before-{n}", event(f"b{n}")) for n in range(events))):
        place.itl(*step.args, text=step.text)


def older(place):
    """What an older itl left: all entries in the first segment of the folder `journal`."""
    started(place, 5)
    [events] = place.tops[1].rglob("events")
    data, folder = events.read_bytes(), events.parent / "journal/0000000000000000"
    size = int.from_bytes(data[:4], "little")
    base = json.dumps([0, {"parent": data[4 + size:68 + size].decode(), "start": 0, "checkpoint": None}], separators=(",", ":")).encode()
    digest = hashlib.sha256(base).hexdigest()
    folder.mkdir(parents=True)
    (folder / "events").write_bytes(b"ITLSEG01" + len(base).to_bytes(4, "little") + base + digest.encode() + data)
    (folder.parent / "CURRENT").write_text(json.dumps({"number": 0, "sha256": digest}, separators=(",", ":")))
    shutil.rmtree(events.parent / "rows-3")
    for name in ("events", "ends"):
        (events.parent / name).unlink()


def without_rows(place):
    started(place, 40)
    for rows in place.tops[1].rglob("rows-*"):
        shutil.rmtree(rows)


def restoring(place):
    """A repository whose journal is gone, and a backup of it elsewhere."""
    started(place, 40)
    safe = place.repository.parent / "safe"
    safe.mkdir(mode=0o700)
    backup = json.loads(place.itl("backup", str(safe)))["path"]
    shutil.rmtree(place.tops[1] / "local")

    def again(other, **environment):
        try:
            other.itl("restore", backup, "--by", "person", **environment)
        except Stopped as stopped:
            if "`itl work init` finds it" not in str(stopped):
                raise
            other.itl("init", **environment)

    return [Step("restore", backup, "--by", "person", proof=named, again=again), request("on", ACTIVATE), request("after", event("a"))]


def noted(*keys, size=0):
    """Some events in the journal of a checkout, confirmed once all of them can be looked up."""
    text = json.dumps([{"source": "cut", "key": key, "kind": "Noted", "version": 1, "inputs": [], "data": {"names": ["x" * 40] * size}} for key in keys])
    ids = json.dumps([hashlib.sha256(f"itl-event/v1\0cut\0{key}".encode()).hexdigest()[:32] for key in keys])
    return Step("events", "append", text=text, proof=lambda place: len(json.loads(place.itl("events", "lookup", text=ids))) == len(keys))


def notes(place, *steps):
    for step in steps:
        place.itl(*step.args, text=step.text)


def in_format(number):
    return lambda place: json.loads(place.itl("history", "--json"))["format"] == number and place.events() >= 2


UPGRADE, DOWNGRADE = Step("history", "upgrade", proof=in_format(2)), Step("history", "downgrade", proof=in_format(1))
# Somebody goes back, is interrupted, and then wants the new format after all.
TURN = Step("history", "downgrade", proof=lambda place: place.events() >= 2, again=lambda place, **rest: place.itl("history", "upgrade", **rest))
# Each change of the form meets what another one left. Later ones change it again, so only the events have to stay.
FORMS = {words: Step("history", *words.split(), proof=lambda place: place.events() >= 301) for words in ("upgrade", "downgrade", "pack", "pack --free")}
PACK = Step("history", "pack", "--free", proof=lambda place: json.loads(place.itl("history", "--json"))["packs"] > 0 and place.events() >= 2)


COMPRESS = Step("pack", "--free", proof=lambda place: json.loads(place.itl("audit"))["packs"] > 0)


def many(name, count):
    return noted(*(f"{name}/{n}" for n in range(count)))


# What happens before, which returns the steps to cut unless they follow here.
SCENARIOS = {
    "write": (lambda place: started(place, 2), lambda: [request("r", event("e")), request("s", event("f"))]),
    "init": (lambda place: None, lambda: [INIT, UPDATE, request("first", event("e"))]),
    "writes": (lambda place: started(place, 5), lambda: list(writes())),
    # The rows of 512 entries go to a table.
    "rotate": (lambda place: started(place, 500), lambda: list(writes())),
    # The older part compressed, twice.
    "pack": (lambda place: started(place, 110), lambda: [COMPRESS, *(request(f"m{n}", *(event(f"m{n}-{i}") for i in range(90))) for n in range(2)), COMPRESS, request("after", event("a"))]),
    "rebuild": (without_rows, lambda: [request("after", event("a"))]),
    "restore": (restoring, None),
    # From the format of an older itl.
    "upgrade": (older, lambda: [Step("upgrade", proof=named), request("after", event("a"))]),
    "checkout/first": (lambda place: None, lambda: [noted("a"), noted("b")]),
    "checkout/append": (lambda place: notes(place, noted("x"), noted("y")), lambda: [noted("a"), noted("b", "c", size=60)]),
    # The rows of so many events go to a table.
    "checkout/rotate": (lambda place: notes(place, many("x", 1200)), lambda: [many("y", 1200), noted("b")]),
    # The same with one file for all payloads, and the change to that and back.
    "one-file/append": (lambda place: notes(place, noted("x"), UPGRADE, noted("y")), lambda: [noted("a"), noted("b", "c", size=60), noted("a", "d")]),
    "one-file/rotate": (lambda place: notes(place, UPGRADE, many("x", 1200)), lambda: [many("y", 1200), noted("b")]),
    "one-file/upgrade": (lambda place: notes(place, noted("x"), noted("y")), lambda: [UPGRADE, noted("a")]),
    "one-file/downgrade": (lambda place: notes(place, noted("x"), UPGRADE, noted("y")), lambda: [DOWNGRADE, noted("a")]),
    "one-file/forms": (lambda place: notes(place, noted("x"), many("y", 300)), lambda: [
        *map(FORMS.get, ("upgrade", "downgrade", "upgrade", "pack", "pack --free", "downgrade")), noted("a"), *map(FORMS.get, ("upgrade", "pack --free")), noted("b")]),
    # The older part compressed. Its blocks have 64 KB of events or 4 MB of payloads, some from the time of the first format.
    "packed/pack": (lambda place: notes(place, noted("x"), many("y", 300), UPGRADE), lambda: [PACK, noted("a"), many("z", 300), PACK, noted("b")]),
    "packed/again": (lambda place: notes(place, UPGRADE, many("x", 300), PACK, many("y", 300)), lambda: [PACK, noted("a")]),
    "packed/payloads": (lambda place: notes(place, noted("x"), UPGRADE, noted(*"mnopq", size=20000)), lambda: [PACK, noted("a")]),
    "packed/append": (lambda place: notes(place, UPGRADE, many("x", 300), PACK, noted("y")), lambda: [noted("a"), noted("b", "c", size=60)]),
    "packed/turn": (lambda place: notes(place, UPGRADE, many("x", 300), PACK, noted("y")), lambda: [TURN, noted("a")]),
    "packed/downgrade": (lambda place: notes(place, UPGRADE, many("x", 300), PACK, noted("y")), lambda: [DOWNGRADE, noted("a")]),
}


class Disk:
    """Files and folders by inode, as they are and as they were last synced."""

    def __init__(self, tops):
        self.now, self.safe, self.folders, self.pending = {}, {}, {}, []
        # Parts of files that were written since the last sync, and those that a failed sync lost.
        self.fresh, self.lost = collections.defaultdict(list), collections.defaultdict(list)
        self.tops = {str(top): self._scan(top) for top in tops}
        self.held = {folder: dict(names) for folder, names in self.folders.items()}

    def _scan(self, folder):
        inode = folder.stat().st_ino
        self.folders[inode] = {}
        for path in folder.iterdir():
            self.folders[inode][path.name] = self._scan(path) if path.is_dir() else path.stat().st_ino
            if path.is_file():
                self.now[path.stat().st_ino] = self.safe[path.stat().st_ino] = path.read_bytes()
        return inode

    def _find(self, path):
        """The inode of a path's folder and its last name, or None if it is outside."""
        for top, inode in self.tops.items():
            if path.startswith(top + "/"):
                *folders, name = path[len(top) + 1:].split("/")
                for folder in folders:
                    inode = self.folders[inode][folder]
                return inode, name
        return None, None

    def _name(self, step, folder, name, inode):
        """Give a name to an inode, or take it away."""
        self.pending.append((step, folder, name, inode))
        self._put(self.folders, folder, name, inode)

    @staticmethod
    def _put(folders, folder, name, inode):
        if inode is None:
            folders[folder].pop(name, None)
        else:
            folders[folder][name] = inode

    def apply(self, step, what, rest, data):
        if what == "full":
            # Injected ENOSPC precedes the write. In particular a failed
            # overwrite at byte zero leaves the previous proposal intact.
            return
        if what in ("rename", "link"):
            (old, before), (new, after) = map(self._find, rest.split("\t"))
            if old is not None and new is not None:
                inode = self.folders[old][before]
                if what == "rename":
                    self._name(step, old, before, None)
                self._name(step, new, after, inode)
            return
        inode, _, rest = rest.partition(" ")
        inode = int(inode)
        if what in ("create", "mkdir", "unlink"):
            folder, name = self._find(rest)
            if folder is None:
                return
            if what == "mkdir":
                self.folders[inode], self.held[inode] = {}, {}
            elif what == "create":
                self.now[inode] = self.safe[inode] = b""
            self._name(step, folder, name, None if what == "unlink" else inode)
        elif what == "folder" and inode in self.folders:
            self.held[inode] = dict(self.folders[inode])
            self.pending = [change for change in self.pending if change[1] != inode]
        elif inode in self.now and what in ("sync", "fail"):
            if what == "sync":
                self.safe[inode] = self.most(inode)
            else:
                self.lost[inode] += self.fresh[inode]
            self.fresh[inode] = []
        elif inode in self.now:
            at, old, end = int(rest), self.now[inode], int(rest) + len(data)
            self.now[inode] = old[:at].ljust(at, b"\0") + (data + old[end:] if what == "write" else b"")
            self.fresh[inode].append((at, end))
            self.lost[inode] = [part for a, b in self.lost[inode] for part in ((a, min(b, at)), (max(a, end), b)) if part[0] < part[1]]

    def most(self, inode):
        """What can be on the disk at most."""
        data, old = bytearray(self.now[inode]), self.safe[inode]
        for a, b in self.lost[inode]:
            b = min(b, len(data))
            data[a:b] = old[a:b].ljust(max(b - a, 0), b"\0")
        return bytes(data)

    def tree(self, folders=None, content=None):
        """Every file by folder and name."""
        folders, content = folders or self.folders, content or self.now.get

        def inside(folder):
            return {name: inside(inode) if inode in folders else content(inode) for name, inode in folders[folder].items()}

        return {top: inside(inode) for top, inode in self.tops.items()}

    def after_cut(self, rand, mode):
        """One of the disks that a cut can leave now."""
        folders = {folder: dict(names) for folder, names in self.held.items()}
        steps = sorted({change[0] for change in self.pending})
        last = rand.choice([-1, *steps]) if mode not in ("none", "all") else 10**9 if mode == "all" else -1
        for step, folder, name, inode in self.pending:
            if rand.random() < 0.5 if mode == "loose" else step <= last:
                self._put(folders, folder, name, inode)

        def replaced(old, new):
            """What was changed in place. No part waits for another."""
            end, kept = rand.randrange(len(new) + 1), [rand.random() < 0.5 for _ in range(0, len(new), PART)]
            return rand.choice([old, new, new[:end] + old[end:], b"".join(
                (new if there else old)[n * PART:][:PART] for n, there in enumerate(kept))])

        def content(inode):
            old, new = self.safe[inode], self.most(inode)
            if mode == "none" or old == new:
                return old
            if mode == "all":
                return new
            if len(new) >= len(old) and old != (begin := new[:len(old)]):
                old = replaced(old, begin)
                new = old + new[len(old):]
                if len(new) == len(old):
                    return new
            if mode == "zeros" and len(new) > len(old):
                cut = rand.randrange(len(old), len(new))
                return new[:cut] + bytes(len(new) - cut)
            if mode == "gap" and len(new) > len(old):
                end = min(len(new), (len(old) // BLOCK + 1) * BLOCK)
                # Only the length of an entry is gone. That looks like damage, and `itl` refuses it.
                if end - len(old) < 5:
                    return new
                return new[:len(old)] + bytes(end - len(old)) + new[end:]
            end = rand.randint(0 if len(old) == len(new) else min(len(old), len(new)), len(new))
            return rand.choice([old, new, new[:end] + (old[end:] if len(old) == len(new) else b"")])

        return self.tree(folders, content)


def changes(log):
    """The records that power_cut.c wrote."""
    data, at = log.read_bytes(), 0
    while at < len(data):
        end = data.index(b"\n", at)
        head, _, size = data[at:end].decode().rpartition(" ")
        what, _, rest = head.partition(" ")
        yield what, rest, data[end + 1:end + 1 + int(size)]
        at = end + int(size) + 2


def lay(tree, folder, top=True):
    if top:  # The folder itself stays, since a journal knows its repository by it.
        for path in folder.iterdir():
            shutil.rmtree(path) if path.is_dir() else path.unlink()
    else:
        folder.mkdir(mode=0o700)
    for name, inside in tree.items():
        if isinstance(inside, dict):
            lay(inside, folder / name, False)
        else:
            (folder / name).write_bytes(inside)
            (folder / name).chmod(0o600)


def moved(tree, homes):
    """The same tree for a repository at another place."""
    return {name: moved(inside, homes) if isinstance(inside, dict) else homes[1] if name == "home" and inside == homes[0] else inside
            for name, inside in tree.items()}


def moved_all(tree, homes):
    return {top: moved(inside, homes) for top, inside in tree.items()}


def judge(place, steps, done, told, skipped):
    """What the program makes of a disk after `done` steps were confirmed, and somebody was told of so many events."""
    needed = False

    def ask(act):
        nonlocal needed
        try:
            return act(place)
        except Stopped as stopped:
            if needed or not skipped or not stopped.needs():
                raise
        needed = True
        skipped.again(place)
        return act(place)

    try:
        if not all(ask(step.proof) for step in steps[:done][-3:]):
            return "lost", "a confirmed step is not there"
        if told and place.events() < told:
            return "lost", f"somebody was told of {told} events"
        for step in steps[done:done + 2]:
            ask(step.again)
        place.check()
        return "fine", "needed" if needed else ""
    except Stopped as stopped:
        return "refused" if isinstance(place, Checkout) or "damaged journal" in str(stopped) else "lost", str(stopped)


def cut(name, program, recorder, base, tries, threads, ways=(), ignored=lambda what, rest: False, part=(0, 1), leave=False):
    before, steps = SCENARIOS[name]
    origin = (Checkout if "/" in name else Place)(base / "origin", program)
    made = before(origin)
    steps, start = [step for step in (steps() if steps else made) if not (leave and step.built)], Disk(origin.tops).tree()
    local, places = threading.local(), iter(range(10**9))

    def fresh(tree):
        """A place of this thread's own with these files, which belongs to the repository there."""
        if not hasattr(local, "place"):
            local.place = origin if "/" in name else Place(base / f"place-{next(places)}", program)
        for top, folder in zip(tree.values(), local.place.tops, strict=True):
            lay(moved(top, (origin.own, local.place.own)), folder)
        return local.place

    def record(way, at):
        """Run all steps. List the changes, the confirmed steps with how many changes there were by then, and when somebody
        was told of how many events. That is after some trouble, when a question comes first. Also returns the step that
        was left as it was."""
        place, log, confirmed, told, skipped = fresh(start), base / f"log-{way}-{at}", [], (0, 0), None
        log.touch()
        hits = lambda: sum(way == "KILL" or what in ("sync", "fail") for what, *_ in changes(log))
        disk, recording = Disk(place.tops), dict(LD_PRELOAD=str(recorder), POWERCUT_ROOT=str(place.repository.parent), POWERCUT_LOG=str(log))
        confirm = lambda step: confirmed.append((step, sum(1 for _ in changes(log))))
        for step in steps:
            left = max(at - hits(), 0)
            try:
                place.itl(*step.args, text=step.text, **{f"POWERCUT_{way}": str(left)}, **recording)
            except Stopped as stopped:
                if left and leave:
                    skipped = step
                    continue
                if left:
                    with contextlib.suppress(Stopped):
                        events = place.events(**recording)
                        told = sum(1 for _ in changes(log)), events
                elif skipped and stopped.needs():
                    skipped.again(place, **recording)
                    confirm(skipped)
                    skipped = None
                else:
                    raise
                step.again(place, **recording)
            confirm(step)
        return disk, list(changes(log)), confirmed, told, skipped, place

    def after(way, at):
        """The disks that a cut can leave after each change, and the changes that `way` can hit."""
        disk, listed, confirmed, told, skipped, place = record(way, at)
        # A kill is counted by changes, and a failure by syncs of files. Several threads can sync in any order.
        hit = [number for number, (what, *_) in enumerate(listed, 1) if way == "KILL" or what in ("sync", "fail")]
        if way == "FAIL" and at and (len(hit) < at or listed[hit[at - 1] - 1][0] != "fail"):
            sys.exit(f"{name}: sync {at} did not fail as requested")
        first = hit[at - 1] if 0 < at <= len(hit) else at
        last, own, seen, disks = Disk(place.tops).tree(), place.own, set(), []
        for number in range(len(listed) + 1):
            if number and not ignored(*listed[number - 1][:2]):
                disk.apply(number, *listed[number - 1])
            if number < first:
                continue  # The same as without it.
            done, known = sum(count <= number for _, count in confirmed), told[1] if told[0] <= number else 0
            for mode, times in (("none", 1), ("all", 1), ("ordered", tries), ("loose", tries), ("zeros", tries), ("gap", 1)):
                for n in range(times):
                    tree = disk.after_cut(random.Random(f"{name} {way} {at} {number} {mode} {n}"), mode)
                    if (key := (done, known, hashlib.sha256(pickle.dumps(tree)).digest())) not in seen:
                        seen.add(key)
                        what = " ".join(listed[number - 1][:2]).split("/repositories/")[-1] if number else "nothing"
                        disks.append((f"{mode}, after {number}: {what}", moved_all(tree, (own, origin.own)),
                                      [step for step, _ in confirmed], done, known, skipped))
        if disk.tree() != last:
            sys.exit(f"{name}: the recorder missed a change, so this says nothing")
        return disks, range(1, len(hit) + 1)

    def check(job):
        where, tree, *known = job
        return where, *judge(fresh(tree), *known)

    results, shown, runs, count = collections.Counter(), [], collections.Counter(), 0
    pool = ThreadPoolExecutor(threads)
    try:
        for way in ways or ("KILL",):
            # The first run is without trouble, and shows where there can be some.
            todo = [0]
            for turn, at in enumerate(todo):
                mine = turn % part[1] == part[0]
                if at and not mine:
                    continue
                disks, hit = after(way, at)
                if not at and ways:
                    todo += hit
                if not mine:
                    continue
                runs[way] += at > 0
                count += len(disks)
                for where, result, why in pool.map(check, disks):
                    results[result] += 1
                    results["needed"] += why == "needed"
                    if result != "fine" and len(shown) < 5:
                        shown.append({"result": result, "after": f"{way} {at}" if at else "", "cut": where, "why": why[-300:]})
    finally:
        pool.shutdown(cancel_futures=True)
    return {"scenario": name, "steps": len(steps), "kills": runs["KILL"], "fails": runs["FAIL"], "disks": count,
            **{result: results[result] for result in ("fine", "refused", "lost", "needed")}, "examples": shown}


def shared_out(name, count):
    """Cut a checkout's journal in several processes, each in a place of its own. Return one result for all."""
    words, parts = [sys.executable, "-B", *sys.argv, "--only", name], []
    try:
        for n in range(count):
            parts.append(subprocess.Popen([*words, "--part", f"{n}/{count}"], stdout=subprocess.PIPE, text=True))
        rows = [json.loads(part.communicate()[0]) for part in parts]
    finally:
        # If this ends early, each of them still has to remove its own disks.
        for part in parts:
            part.terminate()
        for part in parts:
            part.wait()
    return {**rows[0], **{key: sum(row[key] for row in rows) for key in ("kills", "fails", "disks", "fine", "refused", "lost", "needed")},
            "examples": [example for row in rows for example in row["examples"]][:5]}


STOPS = signal.SIGINT, signal.SIGTERM, signal.SIGHUP


def finish():
    """Whoever stops this again must not interrupt the clean-up, or the disks would stay in memory."""
    for number in STOPS:
        signal.signal(number, lambda *_: None)


def collect_children():
    # A stop can interrupt Popen after fork, before it hands back the child.
    # A stop may also interrupt shutdown while a worker still owns a child.
    children = set()
    for task in Path("/proc/self/task").iterdir():
        with contextlib.suppress(FileNotFoundError):  # the thread exited
            children.update(map(int, (task / "children").read_text().split()))
    for pid in children:
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, signal.SIGTERM)
    for pid in children:
        with contextlib.suppress(ChildProcessError):  # already collected
            os.waitpid(pid, 0)


def stop(number, _):
    finish()
    sys.exit(128 + number)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("program", type=Path)
    parser.add_argument("scenario", nargs="*", help=", ".join(SCENARIOS) + ". All without a name")
    parser.add_argument("--tries", type=int, default=2, help="disks for each way of losing a part")
    parser.add_argument("--threads", type=int, default=min(12, os.cpu_count() or 1))
    parser.add_argument("--kills", action="store_true", help="also kill the command after each change in turn, and run it again")
    parser.add_argument("--fails", action="store_true", help="also let each sync of a file fail in turn, and run the command again")
    parser.add_argument("--leave", action="store_true", help="do not run it again, but go on with the next step")
    parser.add_argument("--ignore-syncs", action="store_true", help="as a control, which has to lose something")
    parser.add_argument("--folder", type=Path, help="where the disks are, in memory without it")
    # How the work on one checkout's journal is shared out.
    parser.add_argument("--only", help=argparse.SUPPRESS)
    parser.add_argument("--part", default="0/1", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if unknown := set(args.scenario) - set(SCENARIOS):
        parser.error(f"no scenario {', '.join(sorted(unknown))}")
    ways = [way for way, wanted in (("KILL", args.kills), ("FAIL", args.fails)) if wanted]
    for number in STOPS:
        if signal.getsignal(number) is not signal.SIG_IGN:  # as after `nohup`
            signal.signal(number, stop)
    memory = Path("/dev/shm")
    with contextlib.ExitStack() as last:
        folder = last.enter_context(tempfile.TemporaryDirectory(prefix="power_cut-", dir=args.folder or (memory if memory.is_dir() else None)))
        last.callback(collect_children)
        last.callback(finish)
        recorder = Path(folder) / "power_cut.so"
        signal.pthread_sigmask(signal.SIG_BLOCK, STOPS)  # a compiler that is killed leaves files too, so let it finish
        subprocess.run(["cc", "-O1", "-shared", "-fPIC", "-o", str(recorder), str(Path(__file__).with_suffix(".c")), "-ldl"], check=True)
        signal.pthread_sigmask(signal.SIG_UNBLOCK, STOPS)
        def run(name, part=(0, 1)):
            return cut(name, str(args.program.resolve()), recorder, Path(folder) / name, args.tries, args.threads, ways,
                       lambda what, rest: args.ignore_syncs and what in ("sync", "folder"), part, args.leave)

        if args.only:
            args.threads = 1
            print(json.dumps(run(args.only, tuple(map(int, args.part.split("/"))))))
            return
        good = True
        for name in args.scenario or SCENARIOS:
            result = shared_out(name, args.threads) if "/" in name else run(name)
            print(json.dumps(result), flush=True)
            good &= result["fine"] == result["disks"]
    sys.exit(0 if good else 1)


if __name__ == "__main__":
    main()
