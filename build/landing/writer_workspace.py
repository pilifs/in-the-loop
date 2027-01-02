"""Move the integration workspace to an admitted SHA without taking a producer's working copy."""

from __future__ import annotations

from contextlib import contextmanager, nullcontext, suppress
from contextvars import ContextVar
import json
from pathlib import PurePosixPath, Path

from factory.base import brief_paths
from factory.landing.commit_writer import Authority, BASE, ChecksRefused, LINE, PREFIX, WriterError
import run_common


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
    from factory.briefs import queue_order
    from factory.briefs import queue_state
    from factory.briefs.run_record import Run

    watcher = queue_state.watcher_root(root)
    data = queue_state.read(watcher)
    for entry in data.get("entries", ()):
        domain = (entry.get("runs") or {}).get("domain")
        if (not domain or entry.get("state") not in ("domain", "review", "final")
                or "domain-land" in entry.get("done", ())):
            continue
        record = Run(watcher, domain).read()
        if record.get("workspace") != workspace or record.get("landed"):
            continue
        if queue_order.waits(data, entry) and queue_order.suspended(entry, record):
            continue  # another brief has the workspace until this one's interrupted run is continued
        if (not entry["runs"].get("review") and not (record.get("queue") or {}).get("watcherLanding")
                and queue_state.effective(data, entry).get("review", "none") == "none"):
            continue
        generation = entry.get("generation") or 0
        if record.get("memberGeneration", generation) != generation:
            raise WriterError("review workspace generation changed")
        return {"workspace": workspace, "domain": domain, "entry": entry["name"], "generation": generation}


def private_phase(root):
    from factory.briefs import early_setup

    name = jj(root, "workspace", "list", "-T", "if(current_workspace, name)")
    if early_setup.is_workspace(name):
        return {"workspace": name, "earlySetup": True}
    return review_owner(root, name)


_REVIEW_LANDING = ContextVar("review_landing", default=None)


@contextmanager
def queue_landing(root, entry):
    """Only the domain-land step can authorize a review-owned submission."""
    domain = entry["runs"]["domain"]
    owner = (root.resolve(), entry["name"], entry.get("generation") or 0, domain)
    if entry["runs"].get("review"):
        note = entry.get("finalNote") or {}
        authorized = note.get("status") in ("ok", "warning", "skipped") and bool(note.get("head"))
    else:
        note = entry.get("reviewNote") or {}
        authorized = note.get("status") in ("skipped", "waived")
    ticket = (owner, note.get("head")) if authorized else None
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


def has_commits(authority, session, base):
    """Whether a session made a commit after BASE that is on the line, or prepared and not landed."""
    return bool(authority.call("rev-list", "--max-count=1", "--fixed-strings", "--grep=LLM-Trace: " + session, authority.ref(LINE),
                               "--glob=" + PREFIX + "prepared/*", "--not", base))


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


class OverlappingEdits(WriterError):
    """A refresh stopped before moving the checkout because the line and this checkout changed the same files."""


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
        raise OverlappingEdits("integration workspace has overlapping uncommitted edits: " + ", ".join(conflicts[:8]))
    # jj merges identical edits itself. Restoring old files first leaves a window for
    # an interruption to erase an addition or overwrite a concurrent edit.
    jj(root, "rebase", "-r", "@", "-d", tip, snapshot=True)
    if run_common.working_parents(root) != [tip]:
        raise WriterError("integration workspace refresh has no matching parent receipt")
    return {"commit": tip, "state": "refreshed"}


class RevisionPath:
    """The small path interface a merge reads, bound to a single Git tree."""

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


class SourceConflict(WriterError):
    """Only an authored conflict can be handed to the watcher for judgment."""

    reason = "conflict"

    def __init__(self, paths, updates):
        super().__init__("merge needs judgment in " + ", ".join(paths[:8]))
        self.updates = updates


def _write_inputs(folder, updates):
    for path, text in updates.items():
        file = folder / path
        if file.is_symlink() or not file.resolve().is_relative_to(folder):
            raise WriterError("invalid merge output " + path)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)


def _check_render(folder, updates):
    from factory.landing import merge_resolution as resolver

    for path, text in updates.items():
        target = folder / path
        if (target.is_symlink() or not target.resolve().is_relative_to(folder)
                or target.read_bytes() != text.encode()):
            raise WriterError("renderer changed a merged input: " + path)
    for path in jj(folder, "diff", "--name-only", snapshot=True).splitlines():
        if path not in updates and (resolver.kind(path) in ("work", "findings", "journal")
                                     or resolver.MANIFEST.fullmatch(path)):
            raise WriterError("renderer changed a source file: " + path)


def _shared_briefs(authority, base, expected, incoming):
    """Keep competing definitions at different paths out of the ordinary text merge."""
    def changed(rev):
        names = authority.call("diff", "--name-only", "--no-renames", "-z", base, rev, "--",
                               *(folder + "/*.md" for folder in brief_paths.ACCEPTED), "llm-dlc/loops/*.md")
        return set(filter(None, names.decode().split("\0")))

    left, right = changed(expected), changed(incoming)
    if conflicts := brief_paths.conflicts(left, right):
        raise WriterError(f"competing edits across accepted folders for {conflicts[0]}", reason="conflict")
    return left & right


def merge_candidate(root, expected, incoming, message):
    """Resolve the pinned parents in disposable scratch, never in a producer checkout."""
    from factory.briefs import durable_brief
    from factory.landing import merge_resolution as resolver
    from factory.older import sync
    from factory.landing.writer_checks import Evidence
    from factory.landing.writer_commit import merge_inputs, preparation

    authority = Authority(root)
    parents = [expected, incoming]
    joined = merge_inputs(authority, Evidence(authority, sync.services()), parents, set(), line=expected)
    updates = {
        f"llm-dlc/traces/{sid}/manifest.json": json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
        for sid, doc in joined.items()
    }
    # jj can merge different lines of a single authored entry without flagging a conflict.
    base = authority.call("merge-base", *parents).decode().strip()
    shared = _shared_briefs(authority, base, expected, incoming)
    for path in (resolver.FINDINGS, resolver.queue_state.JOURNAL, *sorted(shared)):
        def read(rev):
            member = RevisionPath(authority, rev) / path
            return member.read_bytes() if member.is_file() else None

        before, left, right = map(read, (base, *parents))
        if left == right or before in (left, right):
            continue
        if path in shared:
            if not before or not durable_brief.is_durable_text(before.decode()):
                continue  # ordinary Markdown still uses jj's source merge
            if left is None or right is None:
                raise WriterError(f"competing deletion at {path}", reason="conflict")
            try:
                updates[path] = durable_brief.merge_deliveries(before.decode(), left.decode(), right.decode())
            except (durable_brief.Problem, ValueError, TypeError, KeyError, AttributeError) as exc:
                raise WriterError(f"cannot reconcile brief deliveries at {path}: {exc}", reason="conflict") from None
            continue
        if left is None or right is None:
            raise WriterError(f"competing deletion at {path}", reason="conflict")
        merged = resolver.MERGES[resolver.kind(path)]((before or b"").decode(), left.decode(), right.decode())
        if merged is None:
            raise WriterError(f"competing edits at {path}", reason="conflict")
        updates[path] = merged

    # A colocated scratch allows the legacy renderers to use Git when needed.
    with preparation(root, parents, sparse=tuple(updates) or (resolver.FINDINGS,)) as folder:
        _write_inputs(folder, updates)
        conflicts = resolver.conflicted(folder)
        if conflicts:
            if manifests := [p for p in conflicts if resolver.MANIFEST.fullmatch(p)]:
                raise WriterError("unresolved trace bindings: " + ", ".join(manifests[:8]), reason="conflict")
            if decisions := set(conflicts).intersection(("llm-dlc/allowlist.json", "llm-dlc/reviewed-findings.json")):
                raise WriterError("redaction decisions require separate review: " + ", ".join(sorted(decisions)), reason="conflict")
            if source := [p for p in conflicts if resolver.kind(p) == "work"]:
                raise SourceConflict(source, updates)
            jj(folder, "sparse", "reset", snapshot=True)
            report = resolver.resolve(folder)
            if report["left"]:
                raise WriterError("unresolved generated files: " + ", ".join(report["left"][:8]), reason="conflict")
            if any("reason" in row for row in report["files"].values()):
                raise WriterError("a generated file renderer failed")
            if "regenerate" in report:
                # Regeneration can initially report another renderer's conflict.
                # Require an affirmative final result even if the files now parse.
                final = report.get("regenerateAgain", report["regenerate"])
                if not final or final["exit"]:
                    again = resolver.regenerate(folder)
                    if not again or again.returncode:
                        raise WriterError("trace regeneration failed")
            _check_render(folder, updates)
        args = [arg for paragraph in message for arg in ("-m", paragraph)]
        jj(folder, "describe", *args, snapshot=True)
        return jj(folder, "log", "--no-graph", "-r", "@", "-T", "commit_id")


def check_selection(authority, selected):
    from factory.briefs import early_setup
    from factory.briefs import queue_state

    root = authority.root
    if queue_state.watcher_root(root).resolve() != root.resolve() or selected["mode"] != authority.mode():
        return "integration workspace or writer generation changed"
    if selected.get("pairRequest"):
        return "automatic pair landings require manual reconciliation after an interruption"
    if name := selected.get("workspace"):
        folder = jj(root, "workspace", "root", "--name", name)
        if (early_setup.is_workspace(name) or review_owner(root, name)
                or str(folder) != selected["folder"]
                or run_common.working_parents(Path(folder)) != [selected["incoming"]]):
            return "producer head or ownership changed"


RESOLUTION_PREFIX = "watcher-merge-"
RESOLUTION_MARKER = ".jj/itl-watcher-merge"


def _resolution(authority, expected, incoming, *, updates=None):
    """Keep one working merge per pinned handoff. Never replay a renderer over a watcher's edits."""
    import fcntl
    from factory.landing import landing
    from factory.landing import merge_resolution as resolver

    root = authority.root
    name = RESOLUTION_PREFIX + incoming
    folder = root.with_name(root.name + "-" + name)
    result = {"state": "needs-resolution", "workspace": name, "folder": str(folder), "incoming": incoming}
    # Only another request for this same producer waits for checkout and rendering.
    with (authority.directory / (name + ".lock")).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        existing = run_common.jj(root, "workspace", "root", "--name", name, snapshot=False)
        creating = existing.returncode != 0
        if creating:
            if updates is None:
                raise WriterError(f"cannot find the previous resolution workspace {name}")
            with landing.sync_lock(root):
                jj(root, "workspace", "add", "--name", name, "--colocate", "--sparse-patterns", "empty",
                   "-r", expected, "-r", incoming, str(folder), snapshot=True)
        elif Path(existing.stdout.strip()) != folder or folder.is_symlink():
            raise WriterError(f"unexpected location for resolution workspace {name}")

        try:
            run_common.lock_workspace(root, folder, f"Retain the merge resolution of {incoming}")
        except run_common.Problem as exc:
            result["unlocked"] = str(exc)  # the merge can be settled all the same, and the next request tries again
        parents = run_common.working_parents(folder)
        marker = folder / RESOLUTION_MARKER
        # A request can stop right after the add. Nobody has worked there while no file is checked out.
        if creating or (len(parents) == 2 and parents[1] == incoming and not marker.is_symlink()
                        and not (marker.is_file() and marker.stat().st_size) and not jj(folder, "sparse", "list")):
            marker.write_text(" ".join([expected, incoming] if creating else parents) + "\n")
        if len(parents) == 1:
            result.update(state="needs-admission", candidate=parents[0])
            parents = authority.call("show", "-s", "--format=%P", parents[0]).decode().split()
        if (len(parents) != 2 or parents[1] != incoming or not authority.ancestor(parents[0], authority.ref(LINE))
                or parents != marker.read_text().split()):
            raise WriterError(f"resolution workspace {name} no longer has the pinned parents")
        result["before"] = parents[0]
        result["landFromIntegration"] = f"python3 llm-dlc/tools/sync.py writer land-candidate {name} --prepare-on-conflict"
        if "candidate" in result:
            return result

        if creating:
            # Materialize outside the integration lock. Apply the same checked unions as a clean landing.
            jj(folder, "sparse", "reset", snapshot=True)
            _write_inputs(folder, updates)
            report = resolver.resolve(folder)
            _check_render(folder, updates)
            settled = [p for p, row in report["files"].items() if row["outcome"] == "resolved"]
            result["settledByRule"] = sorted(set(updates).union(settled))
        else:
            # An interrupted checkout can still have the initial empty sparse pattern.
            if not jj(folder, "sparse", "list"):
                jj(folder, "sparse", "reset", snapshot=True)
            report = resolver.resolve(folder, dry_run=True)
        result["conflicts"] = {p: row["sides"] for p, row in report["files"].items()
                               if row["kind"] == "work" and row["outcome"] == "left"}
        pending = {p for p, row in report["files"].items() if row["outcome"] == "planned"}
        result["pendingGenerated"] = sorted(pending.union(report["left"]) - result["conflicts"].keys())
        return result


def _unsettled(prepared):
    """Where the watcher settles a conflict of a run's own landing. The run's own head stays as it was reviewed."""
    return WriterError(f"needs-resolution: {', '.join(prepared['conflicts']) or 'the merge is not committed'}. Settle it in "
                       f"{prepared['folder']} and commit the whole merge there (llm-dlc/operating-notes.md#managed-runs), "
                       "then repeat this landing" + (f". Git can lose this workspace: {prepared['unlocked']}" if "unlocked" in prepared else ""),
                       reason="conflict")


def _settled(authority, line, incoming):
    """Follow the watcher's merges of exactly this head. Keep each selection for the admission check."""
    known = run_common.workspaces(authority.root)
    selected = {}
    while RESOLUTION_PREFIX + incoming in known and not authority.ancestor(incoming, line):
        prepared = _resolution(authority, line, incoming)
        if "candidate" not in prepared:
            raise _unsettled(prepared)
        incoming = prepared["candidate"]
        selected[Path(prepared["folder"])] = incoming
    return incoming, selected


def _retire_settled(authority, incoming, receipt):
    """Release the workspaces _settled followed. The landing is durable whether or not that succeeds."""
    with suppress(OSError, run_common.Problem):
        known = run_common.workspaces(authority.root)
        # A replay can find a workspace reopened at an earlier head. Visit each at most once.
        while folder := known.pop(name := RESOLUTION_PREFIX + incoming, None):
            parents = run_common.working_parents(folder)
            if len(parents) != 1:
                break
            incoming, = parents
            if _retire_resolution(authority, name, folder, incoming, receipt).get("resolutionWorkspace") != "retired":
                break


def _resolution_workspace(authority, name, folder):
    return (folder and name.startswith(RESOLUTION_PREFIX) and folder == authority.root.with_name(authority.root.name + "-" + name)
            and not folder.is_symlink() and (folder / RESOLUTION_MARKER).is_file())


def _resolution_parents(authority, name, folder, commit):
    """A named resolution still has the ordered parents pinned when the watcher received it."""
    parents = authority.call("show", "-s", "--format=%P", commit).decode().split()
    if len(parents) == 2 and name == RESOLUTION_PREFIX + parents[1] and parents == (folder / RESOLUTION_MARKER).read_text().split():
        return parents


def _integration(incoming, resolutions, candidate):
    """Only a merge made on this attempt is generated. A selected head can itself be a merge."""
    tip = resolutions[-1] if resolutions else incoming
    return dict(version=1, incoming=incoming, resolutions=resolutions, generated=candidate != tip, candidate=candidate)


def _selected_integration(authority, name, folder, before, incoming, candidate):
    # A watcher can select a committed resolution directly. Losing its
    # marker leaves the selected head known and cannot stop admission.
    with suppress(Exception):  # even a timeout reading the resolution cannot veto an otherwise valid request
        if _resolution_workspace(authority, name, folder) and not (folder / RESOLUTION_MARKER).is_symlink():
            parents = _resolution_parents(authority, name, folder, incoming)
            if parents and authority.ancestor(parents[0], before):
                return _integration(parents[1], [incoming], candidate)
    return _integration(incoming, [], candidate)


def _retire_resolution(authority, name, folder, incoming, receipt):
    """Release a clean writer checkout. Keep its registration, ignored files, lock and receipt for replay.

    To remove it for good, bring its files back with `jj sparse reset`, or Git takes them for deleted. Then unlock the Git worktree,
    remove it without force and have jj forget the name."""
    if receipt["state"] not in ("accepted", "satisfied") or not _resolution_workspace(authority, name, folder):
        return receipt
    try:
        if (not _resolution_parents(authority, name, folder, incoming)
                or not authority.ancestor(incoming, receipt["after"])
                or run_common.working_parents(folder) != [incoming]
                or jj(folder, "diff", "--name-only", snapshot=True)):
            return {**receipt, "resolutionWorkspace": "retained"}
        if jj(folder, "sparse", "list"):
            jj(folder, "sparse", "set", "--clear", snapshot=True)
        return {**receipt, "resolutionWorkspace": "retired"}
    except (OSError, WriterError, run_common.Problem):
        # Admission is durable even if the local view could not be retired.
        return {**receipt, "resolutionWorkspace": "retained"}


def _rehearse(services, authority, old, candidate, producer_root):
    """Check a candidate without submitting it or sealing legacy logs."""
    from factory.landing.writer_checks import Evidence
    from factory.landing.held_line import refuse

    refuse(authority, authority.mode(), candidate, old)
    check = Evidence(authority, services, producer_root=producer_root, preview=True)
    tree = authority.call("show", "-s", "--format=%T", candidate).decode().strip()
    request = {"before": old, "candidate": candidate, "tree": tree, "paths": authority.changes(old, candidate),
               "policy": check.policy(candidate)}
    try:
        checked = check.evaluate(request, authority.ancestor(candidate, old))
    except ChecksRefused as exc:
        return {"state": "blocked", **exc.detail}
    return {name: checked[name] for name in ("integrity", "deprecations") if name in checked}


def _guard_preview(root, old, candidate):
    """Use the trusted reader in a bounded process. Its working directory never contains candidate code."""
    import subprocess
    import sys
    from factory.base.places import scratch

    reader = Path(__file__).resolve().parents[2] / "lib/tools/guard_preview.py"
    with scratch("guard-preview-") as folder:
        result = subprocess.run([sys.executable, "-I", "-B", str(reader), str(root.resolve()), folder, old, candidate],
                                cwd=reader.parent, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=12, check=True)
        return json.loads(result.stdout)


def _movement(authority, old, incoming):
    """The writer checks forward ancestry first. Keep the second Git call off that path."""
    from factory.landing import landing

    forward = authority.ancestor(old, incoming)
    already = old == incoming if forward else authority.ancestor(incoming, old)
    return landing.movement(already=already, forward=forward)


def current_receipt(authority, receipt):
    after = authority.current_revision(receipt["after"])
    if not authority.ancestor(after, authority.ref(LINE)):
        raise WriterError("the earlier receipt does not identify an ancestor of this line")
    return receipt if after == receipt["after"] else {**receipt, "after": after, "original": receipt["after"]}


def land_candidate(services, authority, target, message=None, *, dry_run=False, prepare_on_conflict=False,
                   pair_request=None, pair_fence=None):
    """Admit one immutable producer head, rebuilding only the merge on a lost race.

    A dry run takes the same path and is refused for the same reasons. It stops before the submission and drops its merge.
    """
    from factory.briefs import early_setup
    from factory.briefs import queue_state
    from factory.older.sync_commands.writer import attributed, check_owners, submit

    root = authority.root
    if queue_state.watcher_root(root).resolve() != root.resolve():
        raise WriterError("land-candidate belongs to the integration checkout")
    workspaces = run_common.workspaces(root)
    folder = workspaces.get(target)

    def resolve():
        if target in workspaces:
            if (not folder or target == "default" or early_setup.is_workspace(target) or review_owner(root, target)):
                raise WriterError("this workspace requires its watcher's scoped landing")
            if jj(root, "workspace", "root", "--name", target) != str(folder):
                raise WriterError("producer workspace changed")
            parents = run_common.working_parents(folder)
            if len(parents) != 1:
                raise WriterError("select one committed producer revision")
            return parents[0]
        revisions = jj(root, "log", "--no-graph", "-r", target, "-T", 'commit_id ++ "\\n"').split()
        if len(revisions) != 1 or jj(root, "log", "--no-graph", "-r",
                                    f"{revisions[0]} & (working_copies() | conflicts())", "-T", "commit_id"):
            raise WriterError("select one committed, conflict-free revision")
        return revisions[0]

    incoming = resolve()
    if pair_request is not None and (target != incoming or message or prepare_on_conflict or dry_run
                                     or not pair_request or not pair_fence):
        raise WriterError("a watcher request needs one exact revision and no merge options")
    from factory.landing.held_line import refuse
    refuse(authority, authority.mode(), incoming)
    submission = "land-candidate/" + incoming
    if prior := authority.receipt(submission):
        prior = current_receipt(authority, prior)
        return prior if dry_run else _retire_resolution(authority, target, folder, incoming, prior)
    old = authority.ref(LINE)

    def asking():
        return nullcontext() if dry_run else authority.record.asking(submission, incoming)

    def handed_over(updates=None):
        """The watcher merges it by hand. Until that is done, this request has its answer."""
        prepared = _resolution(authority, old, incoming, updates=updates)
        if "candidate" not in prepared and not dry_run:
            with suppress(Exception):  # the workspace is ready for the watcher, whatever comes of the record
                authority.record.turn_away(submission, old, incoming, "conflict", _unsettled(prepared))
        return prepared

    with asking():
        check_owners(authority, old, incoming)
    if (prepare_on_conflict and RESOLUTION_PREFIX + incoming in workspaces
            and not authority.ancestor(incoming, old)):
        return handed_over()
    mode = authority.mode()
    if dry_run and mode["mode"] != "active":
        raise WriterError("writer intake is paused at the cutover barrier")
    selection = {"incoming": incoming, "mode": mode}
    if pair_request:
        selection["pairRequest"] = pair_request
    if folder:
        selection.update(workspace=target, folder=str(folder))

    def fence(_request=None):
        if resolve() != incoming or authority.mode() != mode:
            return "producer head or writer generation changed"
        if pair_request:
            if _request is not None and _request["candidate"] != incoming:
                # The replay has new commit IDs. Check the original ownership
                # again as well as the writer's ordinary candidate checks.
                check_owners(authority, old, incoming)
                return pair_fence(root, pair_request, incoming, old, candidate=_request["candidate"])
            return pair_fence(root, pair_request, incoming, old)

    previous = None
    for _ in range(3):
        with asking():
            old = authority.ref(LINE)
            movement = _movement(authority, old, incoming)
            if pair_request and movement == "already":
                raise WriterError("The original revision is already on the line. Reconcile the request.", reason="fence")
            if reason := fence():
                raise WriterError(reason, reason="fence")
            candidate = incoming
            copies = []
            if pair_request and movement == "merge":
                from factory.landing import pair_replay
                candidate = pair_replay.linear_candidate(authority, old, incoming, copies)
            elif movement == "merge":
                try:
                    candidate = merge_candidate(root, old, incoming, message or [generated_subject("Merge", target)])
                except SourceConflict as conflict:
                    if not prepare_on_conflict:
                        raise WriterError(f"{conflict}. The watcher can retry land-candidate {incoming} "
                                          "--prepare-on-conflict from integration", reason="conflict") from None
                    if reason := check_selection(authority, selection):
                        raise WriterError(reason, reason="fence")
                    check_owners(authority, old, incoming)
                    updates = conflict.updates
                    candidate = None
        if candidate is None:
            return handed_over(updates)
        if dry_run:
            try:
                checked = _rehearse(services, authority, old, candidate, folder)
                if checked.get("state") != "blocked":
                    try:
                        advice = _guard_preview(root, old, candidate)
                    except (Exception, SystemExit):
                        # Only admission checks can refuse a preview.
                        advice = {"state": "unknown", "history": "unknown", "issues": []}
                    checked.update(state="planned", guardAdvice=advice)
                # A scan can outlast the selected head, owner or generation.
                # Recheck before reporting success and retry a moving line.
                check_owners(authority, old, candidate)
                if reason := fence():
                    raise WriterError(reason)
                current = authority.ref(LINE)
                if current != old:
                    result = {"state": "stale", "incoming": incoming, "expected": old, "observed": current}
                    continue
                return {"before": old, "incoming": incoming, "submission": submission, **checked}
            finally:
                if candidate != incoming:
                    abandon_candidate(root, candidate)

        replay = pair_request and candidate != incoming
        integration = (dict(version=2, incoming=incoming, candidate=candidate, kind="pair-replay", before=old)
                       if replay else _selected_integration(authority, target, folder, old, incoming, candidate))
        result = submit(services, authority, submission, old, candidate, producer_root=folder,
                        producer=attributed(services, incoming), fence=fence, predecessor=previous, selection=selection,
                        integration=integration)
        if result["state"] == "blocked" and candidate != incoming and not replay:
            abandon_candidate(root, candidate, failed=True)
        if result["state"] != "stale":
            return _retire_resolution(authority, target, folder, incoming, result)
        previous = result["attempt"]
        if copies:
            pair_replay.discard(root, copies)
        elif candidate != incoming:
            abandon_candidate(root, candidate)
    return result


def land(run, workspace, message, authority, *, attempts=1):
    from factory.landing import landing
    from factory.older.sync_commands.writer import attributed, submit
    from factory.older import sync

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
    generation = len(run.read().get("legs") or [])
    submission = f"land/{name}/{generation}/{source_change}"
    result = authority.receipt(submission)
    resolutions = None  # a replay may still owe cleanup after a lost acknowledgment
    try:
        authority.guard_candidate(incoming)
        if result is not None:
            result = current_receipt(authority, result)
        if result is None:
            from factory.briefs import early_setup
            with authority.record.asking(submission, incoming):
                scope = None
                if early_setup.is_workspace(workspace):
                    if not early_setup.authorized(root, workspace, name, incoming):
                        raise WriterError("advance setup requires its foreground queue landing", reason="owner")
                    scope = {"workspace": workspace, "earlySetup": True}
                elif scope := review_owner(root, workspace):
                    from factory.briefs import queue_state
                    owner, waived = _REVIEW_LANDING.get() or (None, None)
                    if (queue_state.watcher_root(root) != root.resolve() or scope["domain"] != name
                            or run_common.nested_run_refusal("land a reviewed brief")
                            or owner != (root.resolve(), scope["entry"], scope["generation"], name)):
                        raise WriterError("the watcher lands reviewed work through the queue's domain-land step", reason="owner")
                    if waived is not None and waived != [incoming]:
                        raise WriterError("review waiver, skip or final pass no longer matches the incoming workspace", reason="fence")
            from factory.briefs import queue_state as _qs
            if _qs.watcher_root(root).resolve() == root.resolve():
                with landing.sync_lock(root), suppress(WriterError):
                    refresh(authority)
            with landing.timing.stage("preparation", "watcher decisions"):
                landing.commit_pending_decisions(run)
            previous = None
            mode = authority.mode()
            for _ in range(attempts):
                with authority.record.asking(submission, incoming):
                    if run_common.working_parents(folder) != [incoming] or authority.mode() != mode:
                        raise WriterError("producer head or writer generation changed before retry", reason="fence")
                    old = authority.ref(LINE)
                    tip, resolutions = _settled(authority, old, incoming)
                    candidate = tip
                    if _movement(authority, old, tip) == "merge":
                        words = message or (generated_subject("Merge", name + " into the line"),)
                        try:
                            candidate = merge_candidate(root, old, tip, words)
                        except SourceConflict as conflict:
                            prepared = _resolution(authority, old, tip, updates=conflict.updates)
                            if "candidate" in prepared:
                                raise WriterError("the conflict was resolved during preparation. Repeat this landing",
                                                  reason="conflict") from None
                            raise _unsettled(prepared) from None

                def fence(request):
                    if authority.mode() != mode or run_common.working_parents(folder) != [incoming]:
                        return "producer workspace head changed during preparation"
                    if any(run_common.working_parents(path) != [head] for path, head in resolutions.items()):
                        return "resolution workspace head changed during preparation"
                    if not scope and review_owner(root, workspace):
                        return "producer acquired a review owner during preparation"
                    if scope and scope.get("earlySetup"):
                        if not early_setup.authorized(root, workspace, name, incoming):
                            return "the prepared setup head changed"
                    elif scope and "domain" in scope:
                        if (review_owner(root, workspace) != scope or run_common.working_parents(folder) != [incoming]):
                            return "review ownership or workspace head changed during preparation"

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
                    predecessor=previous,
                    integration=_integration(incoming, list(resolutions.values()), candidate),
                )
                if result["state"] in ("stale", "blocked") and candidate != tip:
                    abandon_candidate(root, candidate, failed=result["state"] == "blocked")
                if result["state"] != "stale":
                    break
                previous = result["attempt"]
        if result["state"] not in ("accepted", "satisfied"):
            raise WriterError(json.dumps(result, sort_keys=True))
        if not authority.ancestor(incoming, result["after"]):
            raise WriterError("producer change was rewritten after admission. Review the new head separately")
        if resolutions is None or resolutions:
            _retire_settled(authority, incoming, result)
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
