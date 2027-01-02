"""What the tools of a run share (single_run.py, brief_queue.py, landing.py, queue_keeping.py).

A run is one agent's loop with a watcher outside it. The tools the watcher runs each need the same few things, and
none of them owns these: the clock as a summary prints it, a run's directory and the watcher's state in it, where a
client keeps a session, jj as these tools call it, the workspaces and the loops at work
in a folder, the verification queue as a count, the commits a run made, and the refusal to start a run from
inside one (VF-045).

Until 2026-11-27 these lived in the two controllers that are being retired (llm-dlc/retired.md): the clock, the
state and the refusal in the proof run's, jj and the processes in the streams'. They are here unchanged.

Nothing in this file is a command. Standard library only.
What a turn cost is not here: session_costs.py records it, under one meaning for every client.
"""
from __future__ import annotations

import contextlib
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import time
import weakref
from datetime import datetime
from pathlib import Path

from factory.base.problem import Problem


def home_forms() -> list[tuple[str, str]]:
    """This machine's home directory as text can hold it, each with what a record says in its place: the path
    itself (`~`), and the path with every other character a dash, as a client names a project's folder
    (`-home-user`). The same two forms, with the same replacements, as the redactor's (sync.py,
    personal_literals): a text without them has nothing of the kind `home` for `check` to raise."""
    home = str(Path.home())
    return [(home, "~"), (re.sub(r"[^A-Za-z0-9]", "-", home), "-home-user")]


def portable(text: str, root: Path | str | None = None) -> str:
    """TEXT as a record that is committed may carry it: a path inside the checkout ROOT relative to it, and any
    other path under the user's home with `~` for the home. A commit message, a line of the queue's log, a blocker,
    a round's results and an event are published with the repository, and until 2026-12-06 they named files by
    the absolute path the failing command had printed: `check` raised an error for each commit message, three
    times in two days, and each fix was a history rewrite during a live run (the brief
    in-the-loop-round-workflow-fixes, item 8). A `file://` address keeps its form, with `~` after the scheme.

    The checkout's folder is taken off only where a name inside it follows: the folder itself, with or without its
    last slash, is a place under the home (`cd '~/code/the-checkout/' failed`, where until 2026-12-06 the path was
    cut to nothing before a quote, a bracket or a full stop).

    The path and dashed folder forms use the same literal substitutions as the session log redactor,
    including when the literal is part of a longer name."""
    if not isinstance(text, str) or "/" not in text and "-" not in text:
        return text
    if root is not None:
        for own in dict.fromkeys((str(root), os.path.realpath(root))):
            own = own.rstrip("/")
            if own and own != "/":
                # Not after `file://` (an address is not made relative), only a whole folder name (the checkout
                # in-the-loop is not the start of in-the-loop-other), and only before a name of a file or a folder.
                text = re.sub(rf"(?<!file://)(?<![\w.\-]){re.escape(own)}/(?=[\w@+~$%-]|\.[\w.])", "", text)
    for literal, shown in home_forms():
        text = text.replace(literal, shown)
    return text


def portable_value(value, root: Path | str | None = None):
    """A value of a record (text, list or mapping, nested) with every text in it made portable; keys are left."""
    if isinstance(value, str):
        return portable(value, root)
    if isinstance(value, dict):
        return {k: portable_value(v, root) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [portable_value(v, root) for v in value]
    return value


def now() -> float:
    return time.time()


def span(seconds: float) -> str:
    minutes = int(seconds // 60)
    return f"{minutes // 60} h {minutes % 60:02d} min" if minutes >= 60 else f"{minutes} min"


def stamp(text: str | None) -> float | None:
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError):
        return None


class Run:
    """A run's directory and the watcher's own state in it (watch.json). A tool's own Run says where the directory is."""

    def __init__(self, root: Path, directory: Path):
        self.root = root
        self.dir = directory
        self.path = self.dir / "watch.json"

    def read(self, *, strict=False) -> dict:
        """The state. For whoever only looks, one that can't be read counts as none. STRICT is for whoever writes it or acts on
        it: only a missing file is empty then, and anything else that isn't a JSON object is refused."""
        why = "it holds no whole JSON object"
        try:
            if isinstance(data := json.loads(self.path.read_text()), dict):
                return data
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as e:
            why = getattr(e, "strerror", None) or why
        if strict:
            raise Problem(f"the run's state can't be read: {portable(str(self.path), self.root)} ({why}). The file was left as it "
                          "is: tell the user before anybody changes it")
        return {}

    @contextlib.contextmanager
    def edit(self):
        """The state, to change in place. It is written when the block ends, and not at all when the block fails.

        A watcher and a controller can change different fields at once. The lock covers the read as well as the
        replacement, so both changes stay."""
        self.dir.mkdir(parents=True, exist_ok=True)
        with self.path.with_suffix(".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            data = self.read(strict=True)
            yield data
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=1) + "\n")
            os.replace(tmp, self.path)

    def update(self, **fields) -> dict:
        with self.edit() as data:
            data.update(fields)
        return data


def alive(pid) -> bool:
    try:
        os.kill(int(pid), 0)
    except (TypeError, ValueError, ProcessLookupError):
        return False
    except PermissionError:
        return True
    return True


def transcript(root: Path, session: str) -> Path:
    """Where Claude Code keeps a session of this checkout (as feature-loop.sh's project_dir)."""
    projects = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    return projects / re.sub(r"[^A-Za-z0-9]", "-", str(root)) / f"{session}.jsonl"


def head_change(where: Path) -> str | None:
    r = subprocess.run(["jj", "--quiet", "log", "--no-graph", "-r", "@-", "-T", 'change_id.short(8) ++ " " ++ description.first_line()'],
                       capture_output=True, text=True, cwd=where)
    return r.stdout.strip() or None if r.returncode == 0 else None


def store(directory: str | Path) -> str | None:
    """The jj repository a directory's workspace belongs to: every workspace of one repository gives the same."""
    repo = Path(directory) / ".jj" / "repo"
    try:
        if repo.is_dir():
            return str(repo.resolve())
        return str((repo.parent / repo.read_text().strip()).resolve())
    except OSError:
        return None


def detached(command: list[str], root: Path, log: Path, *, env=None) -> int:
    with open(log, "a") as out:
        p = subprocess.Popen(command, cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                             start_new_session=True)
    return p.pid


def jj(where: Path, *args: str, snapshot: bool = True) -> subprocess.CompletedProcess:
    """jj as these tools call it. Without SNAPSHOT it reads the repository and leaves the working copy unread
    (--ignore-working-copy), which is how a watcher looks at a folder another session is at work in."""
    return subprocess.run(["jj", *([] if snapshot else ["--ignore-working-copy"]), *args], cwd=where,
                          capture_output=True, text=True)


JJ_ROOT_COMMIT = "0" * 40


def working_parents(where: Path) -> list[str]:
    """The committed parents of @ in jj's recorded order, without snapshotting its files."""
    result = jj(where, "log", "--no-graph", "-r", "@", "-T", 'parents.map(|p| p.commit_id()).join("\n")', snapshot=False)
    parents = result.stdout.split()
    if result.returncode or not parents or any(p == JJ_ROOT_COMMIT for p in parents):
        why = ("jj resolved @- to the empty root commit"
               if any(p == JJ_ROOT_COMMIT for p in parents)
               else (result.stderr.strip()[-300:] or "jj named none"))
        raise Problem(f"the line's last commit could not be read: {why}")
    return parents


WORKSPACE_FOLDERS = 'name ++ "\\0" ++ root ++ "\\0"'   # for `jj workspace list -T`: a folder is empty when none is recorded


def workspaces(root: Path) -> dict[str, Path | None]:
    """Each jj workspace of the repository, with its folder when jj knows it. One call lists both. Asking jj for
    each folder in a call of its own, as this did, is a process a workspace: half a second for a repository's
    three dozen, in every command that looks a workspace up, where the one call takes 30 ms. A jj whose listing
    cannot name the folder refuses the template, and only then is each workspace asked for."""
    listed = jj(root, "workspace", "list", "-T", WORKSPACE_FOLDERS, snapshot=False)
    if listed.returncode == 0:
        fields = listed.stdout.split("\0")
        return {name: Path(folder.strip()) if folder.strip() else None
                for name, folder in zip(fields[::2], fields[1::2]) if re.fullmatch(r"[^\s:]+", name)}
    out = {}
    for m in re.finditer(r"^([^\s:]+)(?: \(current\))?:", jj(root, "workspace", "list", snapshot=False).stdout, re.M):
        r = jj(root, "workspace", "root", "--name", m[1], snapshot=False)
        out[m[1]] = Path(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None
    return out


def lock_workspace(root: Path, folder: Path, reason: str) -> None:
    """Keep Git from pruning a lasting workspace while its folder is out of sight.

    A non-colocated jj workspace has no Git entry. Reconciliation can revisit a
    workspace after locking it, so preserve any lock already there and its reason.
    """
    if not os.path.lexists(folder / ".git"):
        return
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        result = subprocess.run(["git", "worktree", "lock", "--reason", reason, str(folder)],
                                cwd=root, env=env, capture_output=True)
        if not result.returncode:
            return
        listed = subprocess.run(["git", "worktree", "list", "--porcelain", "-z"], cwd=root, env=env, capture_output=True)
        entry = b"worktree " + os.fsencode(folder.resolve())
        if not listed.returncode:
            for row in listed.stdout.split(b"\0\0"):
                path, *fields = row.split(b"\0")
                if path == entry and any(field.partition(b" ")[0] == b"locked" for field in fields):
                    return
        why = result.stderr.decode(errors="replace").strip()[-300:]
    except OSError as exc:
        why = str(exc)
    raise Problem(f"could not lock Git worktree {folder}: {why}")


class SameFolder:
    """Whether a path still leads to the folder that was there at the start. It is kept open meanwhile: a deleted folder's number can
    be given to the next one at once, but not while somebody has it open."""
    def __init__(self, folder: Path):
        self.folder, self._open = folder, os.open(folder, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW)
        weakref.finalize(self, os.close, self._open)

    def __bool__(self) -> bool:
        return os.path.lexists(self.folder) and os.path.samestat(os.fstat(self._open), self.folder.lstat())


def take_back(root: Path, name: str, made: SameFolder) -> None:
    """Delete the workspace NAME that the caller has made, and have jj forget it. MADE is its folder, taken right after that.

    While the folder has its link to Git, `jj workspace forget` also removes the Git entry of every workspace whose folder it can't see.
    In a sandbox that can be all the others. So Git first takes away this one entry, with the folder. It refuses a locked workspace,
    and the lasting ones are locked. If the link is still there afterwards, jj isn't asked.

    The files go first and the name last. Once the name is free, somebody can make a new workspace in the same place. Whatever is not
    the folder from before, or can't be deleted, stays where it is and is named."""
    folder, known = made.folder, jj(root, "workspace", "root", "--name", name, snapshot=False)
    if known.returncode or not known.stdout.strip() or Path(known.stdout.strip()).resolve() != folder.resolve():
        raise Problem(f"{folder} is not the folder of the workspace {name}, so both stay as they are")
    if (folder / ".jj/repo").is_dir() or (folder / ".git").is_dir():
        raise Problem(f"{folder} holds the repository itself, so it stays as it is")
    if not made:
        raise Problem(f"{folder} is no longer the folder that was made for the workspace {name}, so both stay as they are")
    why = ""
    if not (folder / ".git").is_file():
        try:
            shutil.rmtree(folder)
        except OSError as exc:
            why = str(exc)
    else:
        gone = subprocess.run(["git", "worktree", "remove", "--force", str(folder)], cwd=root, capture_output=True, text=True)
        why = gone.stderr.strip()[-300:] if gone.returncode else ""
    if why or os.path.lexists(folder):
        raise Problem(f"the temporary workspace {name} is left over in {folder} and stays on jj's list: {why or 'the folder is still there'}")
    forgotten = jj(root, "workspace", "forget", name, snapshot=False)
    if forgotten.returncode:
        raise Problem(f"jj did not forget the workspace {name}: {forgotten.stderr.strip()[-300:]}")


def loops_in(root: Path) -> list[int]:
    """The feature loops at work in this folder: feature-loop.sh runs from a private copy of itself
    (feature-loop.XXXXXX), whatever started it."""
    out = []
    r = subprocess.run(["pgrep", "-u", str(os.getuid()), "-f", "feature-loop"], capture_output=True, text=True)
    for pid in r.stdout.split():
        try:
            words = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
            cwd = Path(os.readlink(f"/proc/{pid}/cwd"))
        except OSError:
            continue
        if cwd == root.resolve() and any(Path(w.decode(errors="replace")).name.startswith("feature-loop.") for w in words[:3]):
            out.append(int(pid))
    return out


SESSION = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def nudge(root: Path) -> str:
    """Say to the pipeline that its queue changed (jobs/pipeline.py nudge). What it answers, or why not."""
    r = subprocess.run([sys.executable, str(pipeline_path(root)), "nudge"], capture_output=True, text=True, cwd=root)
    return r.stdout.strip() if r.returncode == 0 else f"the pipeline took no nudge: {(r.stderr or r.stdout).strip()[-200:]}"


VIEW = "itl-job-lifecycle/v1"
# A job in one of these states is work the queue still has to do here: it can start, it is running, or its
# result waits to be collected. One that is blocked, unschedulable or invalid is nobody's to wait for.
CAN_START = ("queued", "deferred", "waiting")
OUTSTANDING = (*CAN_START, "running", "finished")


def pipeline_path(root: Path) -> Path:
    """The jobs pipeline's entry point in a checkout (jobs/README.md)."""
    return root / "jobs" / "pipeline.py"


def view(root: Path) -> dict | None:
    """The pipeline's view of every job (`jobs/pipeline.py view`): each with its state and the reason, as data.
    None when the queue could not be read, by the pipeline or by us: a queue nobody could read is unknown, and is
    never an empty one."""
    r = subprocess.run([sys.executable, str(pipeline_path(root)), "view"], capture_output=True, text=True, cwd=root,
                       stdin=subprocess.DEVNULL)
    try:
        document = json.loads(r.stdout)
    except ValueError:
        return None
    if (r.returncode or not isinstance(document, dict) or document.get("schema") != VIEW
            or document.get("idle") is None or not isinstance(document.get("jobs"), list)):
        return None
    return document


def in_state(document: dict, *states: str) -> list[str]:
    return [job["id"] for job in document["jobs"] if job["state"] in states]


def jobs(root: Path) -> dict | None:
    """The queue by job: the ids that can start, are running, or are back and not collected, and each collected
    job's status. None when the queue could not be read."""
    document = view(root)
    if document is None:
        return None
    return {"pending": in_state(document, *CAN_START), "running": in_state(document, "running"),
            "finished": in_state(document, "finished"),
            "collected": {job["id"]: (job.get("result") or {}).get("status") or "?" for job in document["jobs"]
                          if job["state"] == "collected"}}


NESTED_RUN_OK = "IN_THE_LOOP_NESTED_RUN"  # "allow": the tests' made-up loops, which start stand-in clients only


def enclosing_loop(cgroup: str = "/proc/self/cgroup") -> str | None:
    """The feature loop whose systemd scope this process runs in (feature-loop-NAME), or None. Every loop
    runs its agent in such a scope, and everything the agent starts inherits it."""
    try:
        text = Path(cgroup).read_text()
    except OSError:
        return None
    m = re.search(r"/(feature-loop-[^/\s]+)\.scope(?:/|$)", text, re.M)
    return m.group(1) if m else None


def nested_run_refusal(what: str, cgroup: str = "/proc/self/cgroup") -> str | None:
    """Why WHAT may not start here, or None. A run started from inside a running loop is a new paid agent session
    that nobody asked for: on 2026-11-27 a queued run's agent started a single-agent run of its own for part of its
    brief, and another read the multi-agent skill to run its brief (VF-045). Starting a run is a person's decision,
    and a watcher's at a person's word, never a step of an agent's work."""
    loop = enclosing_loop(cgroup)
    if not loop or os.environ.get(NESTED_RUN_OK) == "allow":
        return None
    return (f"{what} refused: this process runs inside the loop {loop}, and a loop's agent does not start runs, which "
            f"are new paid sessions (VF-045). Say in your report what the work needs (an independent producer, more "
            f"parallel work) and the watcher puts it to the user. Parallel deterministic work goes to verification "
            f"jobs: python3 jobs/pipeline.py submit.")


def since_revset(since: str) -> str:
    """A revset for `since` that still names one commit when it is a change id that has turned divergent (VF-049: a
    trace rewrite gave the base change a new commit, a bookmark kept the old one visible, and `BASE..@-` failed, so
    the run's commit list went empty). A change id (jj writes them in the letters k to z) is read as its version on
    this line; a commit id is taken as it is."""
    return f"heads(change_id({since}) & ::@-)" if re.fullmatch(r"[k-z]+", since) else since


def commits(root: Path, since: str | None) -> list[str]:
    """The commits on the loop's line after change `since`, oldest first: `change summary`. All of the last five
    without one."""
    revset = f"{since_revset(since)}..@-" if since else "ancestors(@-, 5)"
    r = subprocess.run(["jj", "--quiet", "log", "--no-graph", "--reversed", "-r", revset, "-T",
                        'change_id.short(8) ++ " " ++ description.first_line() ++ "\n"'],
                       capture_output=True, text=True, cwd=root)
    return [line for line in r.stdout.splitlines() if line.strip()] if r.returncode == 0 else []


def turn(path: str | None) -> dict:
    """How far the session's turn has come: tool calls so far, and when it last wrote anything."""
    try:
        file = Path(path)
        with file.open("rb") as stream:  # it can end in the middle of a character
            calls = sum(line.count(b'"type":"tool_use"') + line.count(b'"type": "tool_use"') for line in stream)
        return {"toolCalls": calls, "lastOutput": file.stat().st_mtime}
    except (TypeError, OSError):
        return {"toolCalls": None, "lastOutput": None}
