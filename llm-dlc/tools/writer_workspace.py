"""Move the integration workspace to an admitted SHA without taking a producer's working copy."""

from __future__ import annotations

from contextlib import contextmanager, suppress
from contextvars import ContextVar
import json
import os
from pathlib import PurePosixPath, Path
import sys
import tempfile
import uuid

from commit_writer import Authority, BASE, LINE, WriterError
import run_common


def scratch(prefix):
    """Use the worker's disk scratch or the host cache, even from a bare operator shell."""
    configured_tmp = os.environ.get("TMPDIR")
    root = Path(configured_tmp).resolve() if configured_tmp and Path(configured_tmp).is_absolute() else None
    if root is None or root.is_relative_to("/tmp"):
        root = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "in-the-loop/writer-tmp"
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    return tempfile.TemporaryDirectory(prefix=prefix, dir=root)


def configured(root):
    if root is None or not (root / ".jj").exists():
        return None
    git_dir = root / ".git"
    if not git_dir.exists():
        from git_objects import jj_git_directory

        git_dir = jj_git_directory(root)
        if git_dir is None:
            return None
    if git_dir.is_file():
        pointer = git_dir.read_text().strip()
        if not pointer.startswith("gitdir: "):
            return None
        git_dir = root / pointer.removeprefix("gitdir: ")
        if (git_dir / "commondir").is_file():
            git_dir = git_dir / (git_dir / "commondir").read_text().strip()
    if not (git_dir / "itl-writer-v1").is_dir():
        return None
    writer = Authority(root)
    return writer if writer.ref(BASE) else None


def generated_subject(verb, detail):
    subject = f"{verb} {' '.join(detail.split())}"
    return subject if len(subject) <= 72 else subject[:69].rstrip() + "..."


def review_owner(root, workspace):
    """Resolve ownership from the watcher's active run, never a shared client session."""
    import queue_state
    from run_record import Run

    watcher = queue_state.watcher_root(root)
    data = queue_state.read(watcher)
    for entry in data.get("entries", ()):
        domain = (entry.get("runs") or {}).get("domain")
        if (not domain or entry.get("state") not in ("domain", "review")
                or "domain-land" in entry.get("done", ()) or entry.get("project")):
            continue
        record = Run(watcher, domain).read()
        if record.get("workspace") != workspace or record.get("landed"):
            continue
        if (not (record.get("queue") or {}).get("watcherLanding")
                and queue_state.effective(data, entry).get("review", "none") == "none"):
            continue
        generation = entry.get("generation") or 0
        if record.get("memberGeneration", generation) != generation:
            raise WriterError("review workspace generation changed")
        return {"workspace": workspace, "domain": domain, "entry": entry["name"], "generation": generation}


def private_phase(root):
    name = jj(root, "workspace", "list", "-T", "if(current_workspace, name)")
    return {"workspace": name} if name.startswith("proof-line-") else review_owner(root, name)


_REVIEW_LANDING = ContextVar("review_landing", default=None)


@contextmanager
def queue_landing(root, entry):
    """Only the domain-land step can authorize a review-owned submission."""
    domain = entry["runs"]["domain"]
    note = entry.get("reviewNote") or {}
    owner = (root.resolve(), entry["name"], entry.get("generation") or 0, domain)
    authorized = entry["runs"].get("review") or note.get("status") in ("skipped", "waived")
    ticket = (owner, note.get("head") if note.get("status") == "waived" else None) if authorized else None
    token = _REVIEW_LANDING.set(ticket)
    try:
        yield
    finally:
        _REVIEW_LANDING.reset(token)


def jj(root, *args, snapshot=False):
    result = run_common.jj(root, "--config", "snapshot.max-new-file-size=100MiB", *args, snapshot=snapshot)
    if result.returncode:
        raise WriterError(f"jj {args[0]}: {result.stderr.strip()[:400]}")
    return result.stdout.strip()


# Re-evaluate this selection in the abandon operation. A revision which gained a
# descendant must never be abandoned: jj would rebase the descendant as well.
UNOWNED_HEADS = (
    "visible_heads() ~ working_copies() ~ immutable() ~ bookmarks() ~ remote_bookmarks() ~ tags() ~ conflicts()"
)


def pinned_heads(authority):
    """Keep every prepared or submitted candidate, even before SQLite observes the request."""
    refs = authority.call("for-each-ref", "--format=%(objectname) %(refname)",
                          "refs/itl/writer/v1/prepared/", "refs/itl/writer/v1/candidates/")
    for row in refs.decode().splitlines():
        oid, name = row.split()
        yield oid if "/prepared/" in name else name.split("/")[-2]


def abandon_candidate(root, revision, *, failed=False):
    """Discard only our own disposable scratch or known stale preparation."""
    if not revision:
        return
    with suppress(WriterError):
        authority = Authority(root)
        tip = authority.ref(LINE)
        # An interrupt may have arrived after recording the request or even after admission.
        if not tip or (failed and revision in pinned_heads(authority)):
            return
        jj(root, "abandon", f"({UNOWNED_HEADS}) & {revision} ~ ::{tip}", snapshot=False)


def _matches_tip_file(authority, tip, rel):
    """True when the working-copy file at `rel` is byte- and mode-identical to `tip` (or absent in both)."""
    target = authority.root / rel
    listed = authority.command("--literal-pathspecs", "ls-tree", "-z", tip, "--", rel)
    if listed.returncode != 0:
        return False
    row = listed.stdout.split(b"\0")[0]
    if not row:
        return not target.exists() and not target.is_symlink()
    meta, _ = row.split(b"\t", 1)
    mode, kind, oid = meta.decode().split()
    if kind != "blob" or mode not in ("100644", "100755"):
        return False
    if target.is_symlink() or not target.is_file():
        return False
    try:
        st = target.lstat()
        if bool(st.st_mode & 0o111) != (mode == "100755"):
            return False
        data = target.read_bytes()
    except OSError:
        return False
    return authority.call("cat-file", "blob", oid) == data


def refresh(authority):
    """Call under the integration-workspace lock. Admission itself needs no filesystem changes here."""
    root, tip = authority.root, authority.ref(LINE)
    parents = run_common.working_parents(root)
    if parents == [tip]:
        return {"commit": tip, "state": "current"}
    if len(parents) != 1 or not authority.ancestor(parents[0], tip):
        raise WriterError("integration workspace has a different parent. Preserve its candidate before refreshing")
    dirty = set(jj(root, "diff", "--name-only", snapshot=True).splitlines())
    overlapping = sorted(dirty.intersection(authority.changes(parents[0], tip)))
    conflicts = [path for path in overlapping if not _matches_tip_file(authority, tip, path)]
    if conflicts:
        raise WriterError("integration workspace has overlapping uncommitted edits: " + ", ".join(conflicts[:8]))
    # jj merges identical edits itself. Restoring old files first leaves a window for
    # an interruption to erase an addition or overwrite a concurrent edit.
    jj(root, "rebase", "-r", "@", "-d", tip, snapshot=True)
    if run_common.working_parents(root) != [tip]:
        raise WriterError("integration workspace refresh has no matching parent receipt")
    return {"commit": tip, "state": "refreshed"}


class RevisionPath:
    """The small path interface phase_outputs reads, bound to a single Git tree."""

    def __init__(self, authority, revision, path=PurePosixPath()):
        self.authority, self.revision, self.path = authority, revision, path

    def __truediv__(self, child):
        return RevisionPath(self.authority, self.revision, self.path / child)

    def is_file(self):
        entry = self.authority.call("ls-tree", "-z", self.revision, "--", str(self.path))
        return entry.startswith((b"100644 blob ", b"100755 blob "))

    def read_bytes(self):
        if not self.is_file():
            raise WriterError(f"expected a regular file at {self.revision}:{self.path}")
        return self.authority.call("cat-file", "blob", self.revision + ":" + str(self.path))

    def glob(self, pattern):
        if not self.authority.call("ls-tree", "-z", self.revision, "--", str(self.path)):
            return
        names = self.authority.call("ls-tree", "--name-only", "-z", self.revision + ":" + str(self.path))
        for raw in names.split(b"\0"):
            if raw and PurePosixPath(raw.decode()).match(pattern):
                yield self / raw.decode()


def phase_checks(authority, scope, incoming, expected):
    sys.path.append(str(Path(__file__).resolve().parents[2] / "jobs"))
    from assembly_records import phase_outputs

    base = authority.call("merge-base", incoming, expected).decode().strip()

    def content(rev, path):
        member = RevisionPath(authority, rev) / path
        return member.read_bytes() if member.is_file() else None

    phase_outputs(
        RevisionPath(authority, incoming),
        scope,
        lambda p: content(base, p),
        authority.changes(base, incoming),
        lambda p: content(expected, p),
    )


def merge_candidate(root, expected, incoming, message):
    """Create a private jj candidate beside both working copies. Only its identity is returned."""
    mark = "Prepare private landing " + uuid.uuid4().hex
    jj(root, "new", "--no-edit", expected, incoming, "-m", mark)
    query = "description(substring:" + json.dumps(mark) + ")"
    change = jj(root, "log", "--no-graph", "-r", query, "-T", "change_id")
    if not change or len(change) != 32:
        raise WriterError("the private merge candidate could not be identified")
    conflict = jj(root, "log", "--no-graph", "-r", change, "-T", "conflict")
    if conflict == "true":
        raise WriterError(f"producer must resolve private merge {change} against {expected}")
    args = [arg for paragraph in message for arg in ("-m", paragraph)]
    jj(root, "describe", "-r", change, *args)
    return jj(root, "log", "--no-graph", "-r", change, "-T", "commit_id")


def land(run, workspace, message, authority):
    import landing
    from sync_commands.writer import attributed, submit
    import sync

    root = run.root
    services = sync.services()
    if services.repo.REPO.resolve() != root.resolve():
        raise run_common.Problem("run the writer tools belonging to the integration checkout")
    folder = run_common.workspaces(root).get(workspace)
    if not folder:
        raise run_common.Problem(f"unknown producer workspace {workspace}")
    parents = run_common.working_parents(folder)
    if len(parents) != 1:
        raise run_common.Problem(f"producer workspace {workspace} has {len(parents)} parents; expected a single commit to land")
    incoming = parents[0]
    source_change = jj(folder, "log", "--no-graph", "-r", incoming, "-T", "change_id")
    name = getattr(run, "name", None) or run.dir.name
    generation = (run.read().get("scope") or {}).get("generation") or len(run.read().get("legs") or [])
    submission = f"land/{name}/{generation}/{source_change}"
    result = authority.receipt(submission)
    try:
        if result is None:
            scope = None
            if not workspace.startswith("proof-line-") and (scope := review_owner(root, workspace)):
                import queue_state
                owner, waived = _REVIEW_LANDING.get() or (None, None)
                if (queue_state.watcher_root(root) != root.resolve() or scope["domain"] != name
                        or run_common.nested_run_refusal("land a reviewed brief")
                        or owner != (root.resolve(), scope["entry"], scope["generation"], name)):
                    raise WriterError("the watcher lands reviewed work through the queue's domain-land step")
                if waived is not None and waived != [incoming]:
                    raise WriterError("review waiver no longer matches the incoming workspace")
            import queue_state as _qs
            if _qs.watcher_root(root).resolve() == root.resolve():
                with landing.sync_lock(root), suppress(WriterError):
                    refresh(authority)
            with landing.timing.stage("preparation", "watcher decisions"):
                landing.commit_pending_decisions(run)
            old = authority.ref(LINE)
            if workspace.startswith("proof-line-"):
                sys.path.append(str(Path(__file__).resolve().parents[2] / "jobs"))
                scope = landing.phase_scope(root, run, folder)
                phase_checks(authority, scope, incoming, old)
            candidate = incoming
            if not authority.ancestor(old, incoming) and not authority.ancestor(incoming, old):
                words = message or (generated_subject("Merge", name + " into the line"),)
                candidate = merge_candidate(root, old, incoming, words)

            def fence(request):
                if scope and "domain" in scope:
                    if (review_owner(root, workspace) != scope or run_common.working_parents(folder) != [incoming]):
                        return "review ownership or workspace head changed during preparation"
                elif scope and landing.phase_scope(root, run, folder) != scope:
                    return "phase ownership or generation changed during preparation"

            result = submit(
                services,
                authority,
                submission,
                old,
                candidate,
                producer_root=folder,
                producer=attributed(services, incoming),
                phase=scope,
                fence=fence,
            )
            if result["state"] == "stale" and candidate != incoming:
                abandon_candidate(root, candidate)
        if result["state"] not in ("accepted", "satisfied"):
            raise WriterError(json.dumps(result, sort_keys=True))
        # Publishing the canonical ref also covers an exit before the jj workspace reflects it.
        with landing.sync_lock(root):
            try:
                checkout = refresh(authority)
            except WriterError as exc:
                checkout = {"state": "pending", "reason": str(exc)}
        return {
            "landed": result["state"],
            "commit": result["after"],
            "submission": submission,
            "receipt": result["descriptor"],
            "integrity": result.get("evidence", {}).get("integrity"),
            "workspaceView": checkout,
        }
    except (WriterError, OSError) as exc:
        raise run_common.Problem(str(exc)) from exc
