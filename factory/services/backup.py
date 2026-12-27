"""A private copy each day of the histories that exist only on this machine.

    python3 -m factory.services.backup [FOLDER ...]

One file holds all of itl's journals, the old writer's ledger and its Git refs, and what decisions looked at. It goes to `itl-backups` in `~/.local/state` and
in each FOLDER, which belongs on another disk. The copy is tried at once: it is unpacked, itl reads every journal in it, and no
journal may have lost anything since the last good copy. If there is a problem, the copy is kept with `.problem` in its name,
and no older one is deleted. The newest good copy also goes to the private archive, in case this machine is lost.

`itl-backup.timer` runs this every day, and `python3 factory now` says when there is no good copy, here or in the archive. How
to look into one and bring a journal back: llm-dlc/operating-notes.md#the-daily-backup-of-itls-journals
"""
from __future__ import annotations

import contextlib
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import tarfile
import tempfile

from factory import ROOT
from factory.base import decided
from factory.base.problem import Problem
from factory.words import home, when

NAME = re.compile(r"itl-((\d{6})\d\dT\d{6}Z)(\.problem)?\.tar\.zst")
STAGING = ".itl-backup-"
ID = re.compile("[0-9a-f]{64}")
WORK_ID = re.compile("[0-9a-f]{32}")
DAYS = 14                     # the newest days that keep their copy, besides the first copy of every month
LATE = timedelta(days=2)
SLOT = re.compile(rb'\{"sha256":"([0-9a-f]{64})","tip":(.*)\}\0*', re.DOTALL)    # one of the two in the file `ends`
BLOCK = {"events": 64 << 10, "payloads": 4 << 20}    # how much itl compresses at once
WARN_BYTES = 300_000_000      # confirmed event bytes, including the packed prefix
KIND = "itl-backup"           # a copy in the private archive


def state() -> Path:
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")


def known() -> list[str]:
    """The names of the copies on this machine."""
    try:
        return copies_in(state() / "itl-backups")
    except FileNotFoundError:
        return []


def made(name: str) -> datetime | None:
    """When a copy was made, or None if this is not the name of one."""
    try:
        return datetime.fromisoformat(NAME.fullmatch(name)[1])
    except (TypeError, ValueError):    # another name, or no actual date
        return None


def copies_in(folder: Path) -> list[str]:
    """Only regular files with actual UTC timestamps can count or be retired."""
    return [path.name for path in folder.iterdir() if made(path.name) and not path.is_symlink() and path.is_file()]


def good(names) -> list[str]:
    """The copies without a problem, oldest first."""
    return sorted(name for name in names if (copy := NAME.fullmatch(name)) and not copy[3])


def previous(places: list[Path]) -> Path | None:
    """The first disk records the outcome on all disks. If it was lost, use the latest surviving good copy."""
    first, *others = places
    copies = good(copies_in(first))
    if copies:
        return first / copies[-1]
    return max((place / name for place in others if place.is_dir() for name in good(copies_in(place))),
               key=lambda path: path.name, default=None)


def spare(names) -> set[str]:
    """The good copies that may go. Each day keeps its last one for a while, and each month its first one for good."""
    copies = good(names)
    days = {name[:12]: name for name in copies}
    months = {NAME.fullmatch(name)[2]: name for name in reversed(copies)}
    return set(copies) - {*list(days.values())[-DAYS:], *months.values()}


def archived() -> str:
    """The newest copy that the private archive has given back unchanged, or nothing. One that is only sealed can still be lost with this machine."""
    from artifacts import last_verified
    return max(good(filter(made, [Path(last_verified(KIND) or "").name])), default="")


def overdue(names, away: str, now: datetime) -> list[str]:
    """What somebody has to know of the copies here and the newest one in the archive. Where there never was any, nobody has set this up."""
    copies, last = sorted(filter(made, names)), max(good(names), default="")
    late = lambda name: not name or now - made(name) >= LATE
    since = lambda name: f" since {when(made(name).isoformat(), now)}" if name else ""
    said = []
    if (copies or away) and (copies[-1:] != [last] or late(last)):
        said.append(f"no good backup of itl's journals on this machine{since(last)}. `systemctl --user status itl-backup` says why")
    if away < last and late(away):
        why = "`systemctl --user status itl-backup` and `python3 llm-dlc/tools/artifacts.py status` say why"
        # The warning still matters if the reason cannot be established safely.
        with contextlib.suppress(Problem, OSError, ValueError, subprocess.SubprocessError):
            if private_history(ROOT):
                why = "Backups are intentionally kept on this machine to protect private history."
        said.append(f"no verified backup of itl's journals in the private archive{since(away)}. {why}")
    return said


@contextlib.contextmanager
def held(folder: Path, how=fcntl.LOCK_SH):
    """The lock that itl itself takes on a journal's folder: nobody writes to the journal until it is released."""
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, how)
        yield
    finally:
        os.close(fd)


def ends(tip: bytes, slots: bytes) -> dict:
    """How far the growing files of a journal count, if it is in itl's second format. Its file `ends` has two slots, and a
    power cut can have torn one of them. See engine/local/src/ends.rs. A shared journal is always in it, and has no tip."""
    found = []
    with contextlib.suppress(ValueError, AttributeError):
        if not tip or json.loads(tip).get("this history needs a newer itl") == 2:
            for slot in map(SLOT.fullmatch, (slots[:4096], slots[4096:])):
                if slot and hashlib.sha256(slot[2]).hexdigest().encode() == slot[1]:
                    found.append(json.loads(slot[2]))
    return max(found, key=lambda tip: tip["turn"], default={})


def confirmed(folder: Path) -> dict:
    """The confirmed ends of a journal's folder."""
    with contextlib.suppress(FileNotFoundError):
        return ends(b"" if (folder / "home").exists() else (folder / "tip").read_bytes(), (folder / "ends").read_bytes())
    return {}


def growing(ends: dict) -> dict[str, int]:
    """The files that go on where the packs end, and how many bytes of each count. See engine/local/src/pack.rs."""
    sizes, packs = {}, ends.get("packs")
    for part, block in BLOCK.items():
        if part in ends:    # a shared journal has no payloads
            begin = packs[-1][part] * block if packs else 0
            sizes[f"{part}-{begin}" if begin else part] = ends[part] - begin
    return sizes


def closing(folder: Path, now: dict, end: int) -> bytes:
    """The digest behind the entry of a shared journal that ends at this byte. It covers the digest before that entry, so it
    stands for everything up to there. No byte changes its place, but itl can have packed the older part since: in blocks
    compressed one by one, and a table at the end of the pack says where each of them is. See engine/local/src/pack.rs."""
    from compression import zstd
    [name], packs, size, text = growing(now), now.get("packs", ()), BLOCK["events"], b""
    for block in range((end - 64) // size, (end - 1) // size + 1):    # the digest can lie across two
        if pack := next((pack for pack in packs if block < pack["events"]), None):
            with (folder / f"pack-{pack['sha256']}").open("rb") as file:
                file.seek(40 * (block - pack["events"]) - 8, os.SEEK_END)    # its place and digest, and then the next place
                line = file.read(48)
                place, after = (int.from_bytes(line[at:at + 8], "little") for at in (0, 40))
                file.seek(place)
                text += zstd.decompress(file.read(after - place))
        else:
            with (folder / name).open("rb") as file:
                file.seek((block - (packs[-1]["events"] if packs else 0)) * size)
                text += file.read(size)
    return text[(end - 64) % size:][:64]


def events(folder: Path) -> int:
    """How many events a journal says it has."""
    return (confirmed(folder) or json.loads((folder / "tip").read_bytes()))["head"]["next"]


def may_have_group(file, end: int, size: int) -> bool:
    """A power cut can leave both slots intact but behind a confirmed write.
    A group has a four-byte length, its content and a 64-byte digest. A zero
    length here is space set aside for the next write. Only itl can settle the rest."""
    room = size - end - 4 - 64
    return room > 0 and 0 < int.from_bytes(os.pread(file.fileno(), 4, end), "little") <= room


def pack(tar: tarfile.TarFile, itl: Path) -> list[str]:
    """Everything in itl's folder, each journal as it was at one moment. Say which ones need recovery."""
    problems = []
    largest = 0
    name = lambda path: str(path.relative_to(itl.parent))

    def add(*paths):
        for path in paths:
            with contextlib.suppress(FileNotFoundError):    # a waiting event leaves the queue once it is in the journal
                tar.add(path, name(path), recursive=False)

    def journal(folder):
        """What itl needs of it. Writers give up after two seconds. But the journal only grows, so it is enough to see where
        it ends. A new one has neither file yet."""
        nonlocal largest
        with contextlib.ExitStack() as opened:
            with held(folder):
                counts = confirmed(folder)
                sizes = growing(counts) if counts else {}
                # Packs never change, but itl can put several together into a new one as soon as the lock is free.
                own = ["tip", *(sizes or ["events"]), *(f"pack-{pack['sha256']}" for pack in counts.get("packs", ()))]
                parts = {}
                for key in own:
                    path = folder / key
                    if path.exists():
                        file = opened.enter_context(path.open("rb"))
                        parts[key] = tar.gettarinfo(arcname=name(path), fileobj=file), file
                if counts or "events" in parts:
                    largest = max(largest, counts["events"] if counts else parts["events"][0].size)
                # A whole group past the visible end may already have been acknowledged.
                # In this case keep both growing files before a writer can cut them.
                if any(key.startswith("events") and key in sizes and may_have_group(file, sizes[key], part.size)
                       for key, (part, file) in parts.items()):
                    problems.append(f"{folder.name[:8]}: journal needs recovery before a good backup")
                    for key in sizes:
                        if key in parts:
                            tar.addfile(*parts.pop(key))
                add(folder / "ends")
            for key, (part, file) in parts.items():
                part.size = min(part.size, sizes.get(key, part.size))
                tar.addfile(part, file)
        # Left out are the rows for lookups, since itl makes them again where they are missing, and requests that wait for a writer.
        add(*(path for path in sorted(folder.iterdir()) if path.name not in ("queue", "waiting", "ends", *own) and not path.name.startswith("rows-")))

    add(itl)
    for folder in sorted(itl.iterdir()):
        if folder.name == "repositories":    # the shared journals
            add(folder)
            for shared in sorted(folder.iterdir()):
                add(shared)
                if (shared / "journal").exists():    # an older itl keeps it there, and can replace its files
                    with held(shared):
                        add(*sorted(shared.rglob("*")))
                else:
                    journal(shared)
        elif ID.fullmatch(folder.name):    # the journal of one checkout
            # First what waits, so that no event is missing in both places. One that is in both is recorded only once.
            add(folder, *sorted(folder.glob("queue")), *sorted(folder.glob("queue/*")))
            journal(folder)
        else:
            add(folder, *sorted(folder.rglob("*")))
    if largest > WARN_BYTES:
        print(f"warning: largest journal has {largest:,} event bytes before compression (over 300 MB)", file=sys.stderr)
    return problems


def writer(root: Path, folder: Path) -> None:
    """The old writer's ledger and the words of its refusals, what decisions looked at, and the refs with every commit that
    GitHub's develop doesn't have."""
    from factory.landing.commit_writer import PREFIX, Authority
    from factory.landing.landing_record import TEXTS
    line = Authority(root)
    with (contextlib.closing(sqlite3.connect((line.directory / "events.sqlite").as_uri() + "?mode=ro", uri=True)) as live,
          contextlib.closing(sqlite3.connect(folder / "events.sqlite")) as copy):
        live.backup(copy)
    for file in decided.files(decided.folder(root)):
        shutil.copy(file, folder)
    if (said := line.directory / TEXTS).is_dir():
        shutil.copytree(said, folder / TEXTS)
    if (inventory := line.directory / "private-line").is_dir():
        shutil.copytree(inventory, folder / "private-line")
    refs = line.call("for-each-ref", "--format=%(refname)", PREFIX)
    # Left to itself, Git took 2.4 GB for this. With these settings it takes 0.2 GB and a few seconds more.
    line.call("-c", "pack.threads=1", "-c", "pack.windowMemory=32m", "-c", "core.deltaBaseCacheLimit=4m",
              "bundle", "create", "--quiet", str(folder / "refs.bundle"), "--stdin", data=refs + b"--not\nrefs/remotes/origin/develop\n")


def journals(copy: Path) -> list[Path]:
    """Keep the damaged ID.back after a restore, but only ID is a checkout's journal."""
    return sorted(folder for folder in (copy / "itl").iterdir()
                  if ID.fullmatch(folder.name) and ((folder / "tip").exists() or (folder / "events").exists()))


def asked(words, where, copy: Path, *, expected=None) -> str:
    """What a program says against its part of an unpacked copy, or nothing."""
    try:
        run = subprocess.run(words, cwd=where, env={**os.environ, "XDG_STATE_HOME": str(copy)}, text=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE if expected else subprocess.DEVNULL,
                             stderr=subprocess.PIPE)
    except (OSError, UnicodeError) as no:
        return f"cannot run {words[0]}: {no}"
    if run.returncode:
        return run.stderr.strip().partition("\n")[0] or f"exit {run.returncode}"
    if expected:
        try:
            reply = json.loads(run.stdout)
        except (ValueError, RecursionError):
            return "no readable verification result"
        if not isinstance(reply, dict) or any(type(reply.get(k)) is not type(v) or reply[k] != v for k, v in expected.items()):
            return "verification did not confirm the copied head, entry count and packs"
    return ""


def birth_ns(path: Path, info) -> int | None:
    """Match Core's nanosecond birth time. Linux exposes it through GNU stat but often not Python."""
    if (born := getattr(info, "st_birthtime_ns", None)) is not None:
        return born
    try:
        # %W is whole epoch seconds. %w supplies the fractional digits. Check the lookup still names the same inode.
        result = subprocess.run(["stat", "--printf=%d %i %W %w", "--", str(path)], env={**os.environ, "LC_ALL": "C"},
                                stdin=subprocess.DEVNULL, capture_output=True, text=True)
    except (OSError, UnicodeError):
        return None
    if result.returncode:
        return None
    match = re.fullmatch(r"(\d+) (\d+) (\d+) [^.]+\.(\d{9}) [+-]\d{4}", result.stdout)
    if match and (int(match[1]), int(match[2])) == (info.st_dev, info.st_ino):
        return int(match[3]) * 1_000_000_000 + int(match[4])
    return None


def work_location(root: Path, folder: Path) -> str:
    """The recorded Git folder is diagnostic only. Never run a command or read files there."""
    file = folder / "home"
    if not stat.S_ISREG(file.lstat().st_mode):
        raise ValueError("not a regular file")
    data = json.loads(file.read_bytes())

    def number(value):
        return type(value) is int and 0 <= value < 1 << 64

    if (not isinstance(data, dict) or not isinstance(data.get("path"), str) or not Path(data["path"]).is_absolute()
            or not number(data.get("device")) or not number(data.get("inode"))
            or data.get("born") is not None and not number(data["born"])):
        raise ValueError("invalid repository metadata")

    def matches(path):
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or (info.st_dev, info.st_ino) != (data["device"], data["inode"]):
            return False
        if data.get("born") is None or (born := birth_ns(path, info)) is None:
            return None
        return data["born"] == born

    try:
        same = matches(Path(data["path"]))
    except FileNotFoundError:
        with contextlib.suppress(OSError):
            if matches(root / ".git") is not False:
                return "recorded Git folder appears to have moved to the current checkout"
        return "recorded Git folder absent (moved or removed)"
    except OSError as no:
        return f"cannot inspect the recorded Git folder: {no.strerror or no}"
    if same is None:
        return "cannot tell whether the recorded Git folder was replaced (creation time unavailable)"
    return "" if same else "a different entry occupies the recorded Git folder's path"


def verify_work(copy: Path, folder: Path) -> str:
    """Present the extracted journal as an itl work backup. Core checks its ID, packs, end and full replay."""
    if os.path.lexists(folder / "journal"):
        return "legacy work journal has no confirmed offline backup label"
    end = folder / "ends"
    if not stat.S_ISREG(end.lstat().st_mode) or not (tip := ends(b"", end.read_bytes())):
        return "missing or unreadable confirmed ends"
    # The backup label selects the copied bytes. It cannot attest to continuity with a prior copy (shrunk).
    label = dict(id=folder.name, head=tip["head"], end=tip["events"])
    expected = dict(head=tip["head"]["sha256"], entries=tip["head"]["next"], packs=len(tip.get("packs", [])))
    # Core expects a single link per file. Use the extracted ID directory itself. Only the private
    # unpacking gets a temporary label, exclusively created beside the journals and never in the tar.
    view = folder.parent
    if os.path.lexists(view / "journal"):
        return "ambiguous offline backup layout"
    file = view / "backup.json"
    stream = file.open("x")
    try:
        with stream:
            json.dump(label, stream)
        return asked(["itl", "work", "verify", str(view)], copy, copy, expected=expected)
    finally:
        file.unlink()


def work_problems(root: Path, copy: Path):
    """Enumerate directories, so losing home cannot silently remove a journal from the checks."""
    repositories = copy / "itl/repositories"
    if repositories.is_symlink():
        yield "the work journal directory is a link"
        return
    try:
        folders = sorted(repositories.iterdir())
    except FileNotFoundError:
        return
    except OSError as exc:
        yield f"cannot list the work journals: {exc}"
        return
    for folder in folders:
        what = folder.name[:8]
        if not WORK_ID.fullmatch(folder.name) or folder.is_symlink() or not folder.is_dir():
            yield f"{what}: invalid work journal directory"
            continue
        try:
            if warning := work_location(root, folder):
                print(f"warning: {what}: {warning}. Checking the copied journal offline.", file=sys.stderr)
        except (OSError, ValueError, RecursionError) as no:
            yield f"{what}: cannot read work journal home: {no}"
        try:
            no = verify_work(copy, folder)
        except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
            no = str(exc) or type(exc).__name__
        if no:
            yield f"{what}: work journal verification failed: {no}"


def unreadable(root: Path, copy: Path) -> list[str]:
    """Let itl, Git and SQLite read what they wrote. Itl checks that nothing of a journal is missing or changed. `itl replay`
    would also decode each event, but it holds a list of all of them in memory first."""
    parts = [*((folder.name[:8], ["itl", "history", "check", str(folder)], copy) for folder in journals(copy)),
             ("the writer's refs", ["git", "bundle", "verify", "--quiet", str(copy / "writer/refs.bundle")], root)]
    said = [f"{what}: {no}" for what, words, where in parts if (no := asked(words, where, copy))]
    said.extend(work_problems(root, copy))
    try:
        with contextlib.closing(sqlite3.connect((copy / "writer/events.sqlite").as_uri() + "?mode=ro", uri=True)) as ledger:
            no = ledger.execute("PRAGMA integrity_check").fetchone()[0]
            if no == "ok" and not ledger.execute("SELECT 1 FROM events LIMIT 1").fetchone():
                no = "it is empty"
    except sqlite3.Error as exc:
        no = str(exc)
    return said if no == "ok" else [*said, f"the writer's ledger: {no}"]


def shrunk(last: Path, copy: Path) -> list[str]:
    """Journals only grow. So each one in the last good copy has to be here too, and to go on from where that one ended.
    Its head there is a digest of all that came before."""
    then, lost, gone = {}, [], f"gone since the last good copy, {last.name}"
    with tarfile.open(last) as tar:
        for part in tar:
            path = Path(part.name)
            if path.match("itl/*/*") and path.name in ("tip", "ends") and ID.fullmatch(path.parent.name):
                then.setdefault(path.parent, {})[path.name] = tar.extractfile(part).read()
            if path.match("itl/repositories/*/home") and not (copy / path).exists():
                lost.append(f"{path.parent.name[:8]}: {gone}")
            if path.match("itl/repositories/*/ends") and (now := confirmed((copy / path).parent)):
                was = ends(b"", tar.extractfile(part).read())
                if closing((copy / path).parent, now, was["events"]) != was["head"]["sha256"].encode():
                    lost.append(f"{path.parent.name[:8]}: no longer goes on from the last good copy, {last.name}")
    for journal, files in sorted(then.items()):
        head = (ends(files["tip"], files.get("ends", b"")) or json.loads(files["tip"]))["head"]
        now, what = copy / journal, journal.name[:8]
        if not (now / "tip").exists():
            lost.append(f"{what}: {gone}")
        elif head["next"] and asked(["itl", "events", "changes", "--after", head["sha256"], "--groups", "1", "--offline", str(now)], copy, copy):
            lost.append(f"{what}: no longer goes on from the last good copy, {last.name}")
    return lost


@contextlib.contextmanager
def staging(place: Path):
    with tempfile.TemporaryDirectory(dir=place, prefix=STAGING) as folder:
        path = Path(folder)
        (path / ".unfinished").touch()
        yield path


def publish(file: Path, path: Path) -> None:
    """The file is already on this disk. Flush it and install it without replacing another backup."""
    from artifacts import install
    with file.open("rb") as source:
        os.fsync(source.fileno())
    if not install(file, path):
        raise FileExistsError(f"a backup already exists at {path}")


def save(root: Path, itl: Path, places: list[Path], now: datetime) -> tuple[str, list[str]]:
    """Make a copy, try it, and put it in every place. Returns what is in it, and its problems. A copy that nobody could try
    is still better than none, so whatever goes wrong after the journals were read is only one of the problems."""
    from compression.zstd import CompressionParameter as Set
    first, *others = places
    problems, said = [], "a copy that could not be tried"
    with staging(first) as work:
        new, copy, own = (work / part for part in ("new", "copy", "writer"))
        own.mkdir()
        try:
            writer(root, own)
        except Exception as no:
            problems.append(f"the old writer's store: {no}")
        with tarfile.open(new, "w:zst", options={Set.compression_level: 10, Set.checksum_flag: 1}) as tar:
            problems += pack(tar, itl)
            tar.add(own, "writer")
        size = new.stat().st_size
        try:
            with tarfile.open(new) as tar:
                tar.extractall(copy, filter="data")
            problems += unreadable(root, copy)
            if last := previous(places):
                problems += shrunk(last, copy)
            counts = [events(folder) for folder in journals(copy) if (folder / "tip").exists()]
            said = f"{len(counts)} checkout journals with {sum(counts):,} events"
            shared = copy / "itl/repositories"
            if shared.is_dir() and not shared.is_symlink():
                said += f", {sum(1 for _ in shared.iterdir())} work journal folders"
        except Exception as no:
            problems.append(f"the copy could not be tried: {no!r}")
        # The first place comes last. Install the verified file itself there, without reading it all into memory.
        for place in (*others, first):
            path = place / f"itl-{now:%Y%m%dT%H%M%SZ}{'.problem' if problems else ''}.tar.zst"
            try:
                if place == first:
                    publish(new, path)
                else:
                    with staging(place) as other:
                        publish(shutil.copyfile(new, other / "new"), path)
            except OSError as no:
                problems.append(f"{home(place)}: {no.strerror or no}")
    if not problems:
        for place in places:
            for name in spare(copies_in(place)):
                (place / name).unlink()
    return f"{said}, {size / 1e6:.0f} MB", problems


def private_history(root: Path) -> bool:
    """A restored ledger can still pin private history without the original machine's hold directory."""
    import held_results
    from factory.landing.commit_writer import Authority
    if any(row["state"] != held_results.CLEARED for row in held_results.holds(root)):
        return True
    return bool(Authority(root).mode().get("excluded"))


def hand_over(place: Path) -> str:
    """Seal the newest good copy for the private archive, unless it has that one, and leave the rest to the archive's uploader.
    Whatever goes wrong here, the copies on the disks are as good as before, and the next run comes back to it."""
    try:
        import artifacts
        newest = max(good(copies_in(place)), default="")
        if not newest or artifacts.off():
            return ""
        # A private tip has other pins. Its paths also survive in the journals and
        # command ledger. Keep both complete recovery copies on the local disks.
        if private_history(ROOT):
            return "kept on the local disks while a result waits or stays private"
        with contextlib.closing(artifacts.Archive()) as archive:
            if new := not archive.rows(kind=KIND, logical=f"itl-backups/{newest}"):
                archive.capture(place / newest, KIND, f"itl-backups/{newest}")
        artifacts.kick(own_unit=True)
        return f"sealed for the private archive: {newest}" if new else ""
    except Exception as no:
        return f"not sealed for the private archive, the next run tries again: {no}"


def main(folders: list[str]) -> int:
    os.umask(0o077)
    places = [Path(folder) / "itl-backups" for folder in (state(), *folders)]
    for place in places:
        if not place.parent.is_dir():
            raise Problem(f"there is no folder {place.parent}")
        place.mkdir(mode=0o700, exist_ok=True)
        info = place.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise Problem(f"choose a private folder of your own for backups, without a symlink at {place}")
    if len({place.stat().st_dev for place in places}) < len(places):
        raise Problem("two of the places are on the same disk")
    try:
        with held(places[0], fcntl.LOCK_EX | fcntl.LOCK_NB):
            # A destination may also hold other applications' private files.
            for left in (path for place in places for path in place.glob(STAGING + "????????")):
                if left.is_dir(follow_symlinks=False) and (left / ".unfinished").is_file(follow_symlinks=False):
                    shutil.rmtree(left)
            said, problems = save(ROOT, state() / "itl", places, datetime.now(timezone.utc))
            sealed = hand_over(places[0])
    except BlockingIOError:
        raise Problem("another backup is at work") from None
    print(f"{said}, in {' and '.join(map(home, places))}", *(f"problem: {line}" for line in problems), *filter(None, [sealed]), sep="\n")
    return 1 if problems else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except Problem as no:
        raise SystemExit(f"no backup: {no}") from None
