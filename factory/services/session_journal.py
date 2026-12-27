"""Off by default. The only write entry point creates a fresh, disposable ITL repository."""
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import shutil
import subprocess

from factory.base.places import scratch
from factory.services import dark_box, session_events as cuts


@dataclass(frozen=True)
class Prefix:
    head: str
    seq: int
    view: cuts.View

    def export(self):
        """Portable logical prefix. Keep its digest independently of the exported bytes."""
        return cuts._encode(dict(form=cuts.FORM, repo=self.view.repo, seq=self.seq,
                                 events=list(self.view.events.values())))

    def digest(self):
        return hashlib.sha256(self.export()).hexdigest()


def read(work, repo):
    """One ask, one head. Never join pages from different moments or answer from a truncated prefix."""
    result = work.ask({"list": {"limit": cuts.LIMIT + 1}})
    page, = result["answers"]
    rows = page["events"]
    if (page["after"] is not None or len(rows) > cuts.LIMIT or len(rows) != result["seq"]
            or any(row["seq"] != n for n, row in enumerate(rows, 1))):
        raise cuts.Gap("journal prefix incomplete or over limit")
    view = cuts.replay(repo, (r["event"] for r in rows))
    if len(view.events) != len(rows):
        raise cuts.Conflict("journal contains duplicate identities")
    return Prefix(result["head"], result["seq"], view)


class _Rehearsal:
    def __init__(self, work, repo):
        self._work = work
        self.repo = repo

    def read(self):
        return read(self._work, self.repo)

    def append(self, *rows, expect=None):
        """Check the whole batch before recording anything. A stale reader must reconsider."""
        prefix = self.read()
        fresh = []
        for row in rows:
            if prefix.view._add(row):
                fresh.append(prefix.view.events[row["id"]])
        if not fresh:
            return prefix
        if expect is not None and expect != prefix.head:
            raise cuts.Conflict("journal head moved")
        itl = dark_box.client()
        # ITL itself ignores actor/time on retries. Check the full envelope even on a racing repeat.
        request = hashlib.sha256(cuts._encode(["session/v1", *[r["id"] for r in fresh]])).hexdigest()
        try:
            self._work.apply(*({"record": r} for r in fresh), id=request, expect=prefix.head)
        except (itl.Refused, itl.Conflict) as error:
            raise cuts.Conflict("journal write refused or moved") from error
        current = self.read()
        if any(current.view.events.get(r["id"]) != r for r in fresh):
            raise cuts.Conflict("journal recorded a different event")
        return current

    def restore(self, data, digest):
        """Replay a known logical prefix into a new empty journal, without copying any index."""
        import json
        if (type(data) is not bytes or len(data) > (cuts.MAX_BYTES + 1) * cuts.LIMIT + 1024
                or hashlib.sha256(data).hexdigest() != digest):
            raise cuts.Invalid("wrong prefix digest")
        try:
            doc = json.loads(data)
        except (ValueError, RecursionError):
            raise cuts.Invalid("invalid prefix encoding") from None
        if (type(doc) is not dict or doc.keys() != {"form", "repo", "seq", "events"}
                or type(doc["form"]) is not int or type(doc["seq"]) is not int
                or type(doc["events"]) is not list or len(doc["events"]) != doc["seq"] or doc["seq"] > cuts.LIMIT):
            raise cuts.Invalid("invalid prefix fields")
        prefix = self.read()
        if prefix.seq or doc["form"] != cuts.FORM or doc["repo"] != self.repo:
            raise cuts.Invalid("wrong restore target")
        view = cuts.replay(self.repo, doc["events"])
        if Prefix("", len(view.events), view).export() != data:
            raise cuts.Gap("incomplete or noncanonical backup")
        return self.append(*view.events.values(), expect=prefix.head)


def _environment(root):
    # No inherited credentials, remote, ordinary list cache, hook identity or transfer state.
    return dict(PATH=os.defpath, LANG="C.UTF-8", HOME=str(root / "home"), TMPDIR=str(root),
                XDG_CONFIG_HOME=str(root / "config"), XDG_CACHE_HOME=str(root / "cache"),
                XDG_STATE_HOME=str(root / "state"), XDG_DATA_HOME=str(root / "data"),
                GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull, ITL_HOOKS="off",
                ITL_ORIGINALS_HOME=str(root / "archive"), ITL_ORIGINALS_CACHE=str(root / "list-cache"),
                ITL_ORIGINALS_STORE="dir:" + str(root / "store"), ITL_ORIGINALS_UPLOAD="manual",
                ITL_TRANSFERS_HOME=str(root / "transfers"))


@contextmanager
def rehearsal(repo):
    """No path to a live journal or storage endpoint is accepted."""
    if not cuts._opaque(repo):
        raise cuts.Invalid("expected repository reference")
    with scratch("session-events-") as name:
        root = Path(name)
        env = _environment(root)
        folder = root / "repo"
        declarations = folder / ".itl/events"
        declarations.mkdir(parents=True)
        shutil.copyfile(cuts.KINDS, declarations / cuts.KINDS.name)
        program = dark_box.program()
        for command in (["git", "init", "-q", "--template="], [program, "work", "init"],
                        [program, "work", "kinds", "update", "--by", "service:session-rehearsal"]):
            subprocess.run(command, cwd=folder, env=env, stdin=subprocess.DEVNULL,
                           capture_output=True, check=True, timeout=5)

        def run(args, text, directory, timeout):
            done = subprocess.run(args, input=text, cwd=directory, timeout=timeout, capture_output=True, env=env)
            return done.returncode, done.stdout, done.stderr.decode(errors="replace")

        itl = dark_box.client()
        work = itl.Work(folder, program=program, by=itl.service("session-rehearsal"), code="session-v1", timeout=5, run=run)
        yield _Rehearsal(work, repo)
