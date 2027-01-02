"""Freeze only the producer's selected paths in a sparse, private jj workspace."""

from __future__ import annotations

import contextlib
import sys
import json
from pathlib import Path
import uuid

from factory.landing import change_log, commit_origin
from factory.landing.commit_writer import Authority, LINE, WriterError, key
from factory.base.places import scratch
from factory.landing.writer_workspace import abandon_candidate, jj, private_phase, refresh
import run_common


def selected(paths, only):
    if only is None:
        return paths
    return [p for p in paths if any(q == "." or p == q or p.startswith(q + "/") for q in only)]


def _oversized_file(authority, only, tracked):
    import checkpoint

    names = authority.call(
        "--literal-pathspecs", "ls-files", "--others", tracked, "--exclude-standard", "-z", "--", *(only or [])
    )
    for raw in set(filter(None, names.split(b"\0"))):
        path = authority.root / raw.decode()
        try:
            size = path.lstat().st_size
        except FileNotFoundError:
            continue
        if size > checkpoint.MAX_BLOB and path.is_file():
            return f"{raw.decode()}: {size} bytes exceeds the {checkpoint.MAX_BLOB}-byte admission limit"
    return None


def check_sizes(authority, only):
    # jj can leave an oversized new file out of its snapshot. Check before freezing the scope.
    # Git can read every tracked file for --modified even with a short path list. If every
    # selected file fits, including unchanged ones, we don't need to know which ones changed.
    if only:
        # An unreadable name or directory may belong to an unchanged file.
        with contextlib.suppress(OSError, UnicodeDecodeError):
            if _oversized_file(authority, only, "--cached") is None:
                return
    if problem := _oversized_file(authority, only, "--modified"):
        raise WriterError(problem)


@contextlib.contextmanager
def preparation(root, parents, *, full=False, sparse=(), abandon=False):
    from factory.landing import landing

    name = "prepare-" + uuid.uuid4().hex
    with scratch("itl-writer-") as tmp:
        folder = Path(tmp) / "workspace"
        args = [arg for parent in parents for arg in ("-r", parent)]
        with landing.sync_lock(root):
            jj(
                root,
                "workspace",
                "add",
                "--name",
                name,
                "--colocate" if full or sparse else "--no-colocate",
                "--sparse-patterns",
                "full" if full else "empty",
                *args,
                str(folder),
                snapshot=True,
            )
            made = run_common.SameFolder(folder)
        failed = False
        try:
            if sparse:
                jj(folder, "sparse", "set", *(arg for path in sparse for arg in ("--add", path)), snapshot=True)
            yield folder
        except BaseException:
            failed = True
            raise
        finally:
            scratch_cid = None
            if abandon or failed:
                with contextlib.suppress(WriterError):
                    scratch_cid = jj(folder, "log", "--no-graph", "-r", "@", "-T", "commit_id", snapshot=False)
            try:
                run_common.take_back(root, name, made)
            except run_common.Problem as exc:
                if not failed:
                    raise WriterError(str(exc)) from None
                print(f"warning: {exc}", file=sys.stderr)    # the first fault is the one to raise
            if (abandon or failed) and scratch_cid:
                abandon_candidate(root, scratch_cid, failed=failed)


def _join_manifests(checker, left, right, bound=None):
    """Recognize a checkout-relative rendering of the same cut.

    Older syncs shortened edited paths by the checkout doing the capture,
    even when the manifest recorded another workspace. Accept only the exact
    projection into this producer's folder. Keep the original spelling and
    let the normal union verify every other field and binding.
    """
    import trace_publication
    merged = trace_publication.union(left, right, retain_bindings=True, bound=bound)
    if merged is not None:
        return merged
    log = left.get("log") or {}
    if (not isinstance(log, dict) or not log.get("cutId") or log != right.get("log")
            or not left.get("workspace") or left["workspace"] != right.get("workspace")
            or left.get("files_touched") == right.get("files_touched")):
        return None
    producer = checker.s.state.without_home(str(checker.producer_root))
    if not producer or producer == left["workspace"]:
        return None
    prefix = producer + "/"
    for original, local in ((left, right), (right, left)):
        paths = original.get("files_touched")
        if not isinstance(paths, list) or not all(isinstance(p, str) for p in paths):
            return None
        projected = sorted(p.removeprefix(prefix) for p in paths)
        if projected == local.get("files_touched") and any(p.startswith(prefix) for p in paths):
            return trace_publication.union({**left, "files_touched": paths}, {**right, "files_touched": paths},
                                           retain_bindings=True, bound=bound)
    return None


def merge_inputs(authority, checker, parents, active, *, line=None):
    """Join only manifests changed on both sides. The current capture extends their combined inventory."""
    from factory.landing.writer_checks import MANIFEST

    if len(parents) == 1:
        return {}
    bases = authority.call("merge-base", "--all", "--octopus", *parents).decode().split()
    if len(bases) != 1:
        raise WriterError("a private merge needs one common base")

    def changed(revision):
        paths = authority.call("diff", "--name-only", "--no-renames", "-z", bases[0], revision, "--", "llm-dlc/traces/")
        return {match[1] for path in paths.decode().split("\0") if (match := MANIFEST.fullmatch(path))}

    sources = {}
    for parent in parents:
        for sid in changed(parent):
            sources.setdefault(sid, []).append(parent)
    # A landing already pinned its line. For a private merge select the
    # authority once, even when the producer named its own parent first.
    if line is None and any(len(revisions) > 1 for revisions in sources.values()):
        line = authority.ref(LINE)
    inputs = {}
    for sid, revisions in sources.items():
        if len(revisions) == 1 and (sid not in active or revisions[0] == parents[0]):
            continue
        snapshots = {revision: checker.manifest(revision, sid) for revision in revisions}
        bound = None
        if line and len(revisions) > 1:
            admitted = snapshots[line] if line in snapshots else checker.manifest(line, sid)
            bound = admitted.get("logs", {})
        merged = snapshots[revisions[0]]
        for revision in revisions[1:]:
            merged = _join_manifests(checker, merged, snapshots[revision], bound)
            if merged is None:
                raise WriterError(f"cannot reconcile the parent manifests for {sid}")
        if not merged.get("log"):
            raise WriterError(f"missing parent manifest for {sid}")
        inputs[sid] = merged
    return inputs


def bind_log(logs, log):
    """Bind the digest once. A new private cut can have the same public bytes.

    The stream's current log records its latest cut. The shared inventory keeps the
    first descriptor for those bytes, even after a rotation or a private-only append.
    """
    from trace_publication import CUT_FACTS

    info = logs.setdefault(log["sha256"], {"url": None})
    for field in ("bytes", "lines"):
        if info.get(field) is not None and info[field] != log.get(field):
            raise WriterError("changed trace " + field + " for " + log["sha256"])
        info[field] = log[field]
    if info.get("gzip_bytes") is not None:
        log["gzip_bytes"] = info["gzip_bytes"]
    else:
        info["gzip_bytes"] = log.get("gzip_bytes")
    if not info.get("cutId"):
        info.update({k: log[k] for k in CUT_FACTS if k in log})


def manifests(services, authority, parents, folder, message, change):
    """Only sessions with recent activity in this workspace, plus the identified producer, can add a cut."""
    from factory.older import sync
    from capture_store import CaptureStore, active_sources
    from factory.landing.writer_checks import Evidence

    me = services.state.running_session()
    sessions = active_sources(services, authority, me)
    if not sessions and len(parents) == 1:
        return message, []
    checker = Evidence(authority, services)
    joined = merge_inputs(authority, checker, parents, sessions)
    if not sessions and not joined:
        return message, []
    base = parents[0]
    redact = services.state.Redactor(at=base)
    targets = [f"llm-dlc/traces/{sid}/manifest.json" for sid in sorted(sessions.keys() | joined.keys())]
    for i in range(0, len(targets), 150):
        jj(folder, "sparse", "set", *(arg for target in targets[i : i + 150] for arg in ("--add", target)), snapshot=True)
    for sid in joined.keys() - sessions.keys():
        path = folder / f"llm-dlc/traces/{sid}/manifest.json"
        path.write_text(json.dumps(joined[sid], ensure_ascii=False, indent=2) + "\n")
    store = CaptureStore.producer(authority)
    for sid, source in sorted(sessions.items()):
        prior = joined.get(sid) or checker.manifest(base, sid)
        _, m, _, _ = sync.sync_session(source, redact, "open", prior=prior, save=False, capture=store.snapshot)
        cut = m["log"]["sha256"]
        if (sid, cut) not in services.repo.session_trailers(message):
            message = message.rstrip("\n") + ("\n" if services.repo.session_trailers(message) else "\n\n")
            message += f"LLM-Trace: {sid} sha256:{cut}"
        logs = m["logs"]
        for log in [m["log"], *(agent["log"] for agent in m.get("subagents", []))]:
            bind_log(logs, log)
        text = services.state.without_home(message)
        row = {
            "change_id": change,
            "commit_id": None,
            "immutable": False,
            "summary": services.repo.commit_summary(text),
            "body": sync.commit_body(text),
            "log_sha256": cut,
        }
        other = [sha for s, sha in services.repo.session_trailers(message) if s == sid and sha and sha != cut]
        if other:
            row["also_log_sha256"] = list(dict.fromkeys(other))
        m["commits"] = [r for r in m.get("commits", []) if r.get("change_id") != change] + [row]
        path = folder / f"llm-dlc/traces/{sid}/manifest.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n")
    services.traces.seal_transcripts(list(sessions.values()))
    return message, targets


def companions(authority, snapshot, parents, paths, folder, only):
    """Never take additional files from the producer checkout, even with a partial selection."""
    if len(parents) != 1:
        return []
    authored = [p for p in paths if p.startswith(change_log.ROOT)]
    covered = set()
    for path in authored:
        try:
            raw = change_log.blob(authority.call, snapshot, path)
            if raw is None or change_log.blob(authority.call, parents[0], path) is not None:
                raise WriterError("change notes are append-only: " + path)
            doc = change_log.parse(path, raw)
        except (ValueError, TypeError, KeyError) as exc:
            raise WriterError(f"invalid change record {path}: {exc}") from exc
        if doc["kind"] == "assessment":
            covered.update(doc["evidence"])
        if not set(paths).intersection(doc["evidence"]) and doc["kind"] != "correction":
            raise WriterError("select the evidence in this change as well: " + path)
    try:
        reviews = {path: change_log.blob(authority.call, snapshot, path) for path in paths
                   if path not in covered and path.startswith("verification/projects/") and path.endswith("/review.json")}
    except (ValueError, TypeError, KeyError) as exc:
        raise WriterError(f"invalid review file: {exc}") from exc
    if not authored and any(p == "verification/findings.md" or p.endswith("/cache-review.json") for p in paths):
        print("Consider a change note for a substantive outcome (change_log.py note).", file=sys.stderr)
    if not reviews:
        return []
    try:
        notes = change_log.reviews(authority.call, parents[0], snapshot, reviews)
    except (ValueError, TypeError, KeyError) as exc:
        raise WriterError(f"invalid change record: {exc}") from exc
    extra = []
    for name, raw in notes.items():
        if only is not None:
            evidence = next(iter(change_log.parse(name, raw)["evidence"]))
            print(f"Change note omitted by --only: {name}. Preview with change_log.py review {evidence}.", file=sys.stderr)
            continue
        print("Adding assessment change " + name, file=sys.stderr)
        jj(folder, "sparse", "set", "--add", name, snapshot=True)
        path = folder / name
        if path.resolve() != folder.resolve() / name:
            raise WriterError("change note leaves its private candidate")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as output:
            output.write(raw)
        extra.append(name)
    return extra


def changed_in(folder, revision):
    # --name-only omits a rename's deletion. Select each endpoint independently
    # so --only can still take one side. A copy leaves its source alone.
    template = r'"\0" ++ if(status == "renamed", source.path() ++ "\0") ++ target.path() ++ "\0"'
    return [p for p in jj(folder, "diff", "-r", revision, "-T", template).split("\0") if p]


def moves_in(folder, revision):
    """The files that REVISION moves, as jj pairs them: (old path, new path)."""
    template = r'if(status == "renamed", "\0" ++ source.path() ++ "\0" ++ target.path() ++ "\0")'
    ends = [p for p in jj(folder, "diff", "-r", revision, "-T", template).split("\0") if p]
    return list(zip(ends[::2], ends[1::2]))


def exactly(paths):
    """Filesets for these files and no others. jj reads letters such as é as they are, and no \\u escapes."""
    return ["root-file:" + json.dumps(p, ensure_ascii=False) for p in paths]


def unnamed_deletions(authority, snapshot, parents, named):
    """The files deleted in a merge in progress that no `jj diff` names (VF-156).

    jj takes a missing file for one that moved to a file that looks like it. It then names the new file alone, and nothing
    at all once that one is committed. So the files of the merge are compared with those of its parents joined."""
    gone = set()
    for parent in parents:
        out = authority.call("diff", "--name-only", "--no-renames", "--diff-filter=D", "-z", parent, snapshot)
        gone.update(filter(None, out.decode().split("\0")))
    gone.difference_update(named)
    if not gone:
        return []
    # A few files are asked for by name. A list of the whole repository takes seconds.
    chosen = exactly(sorted(gone)) if len(gone) <= 150 else []
    files = lambda folder, revision: set(jj(folder, "file", "list", "-r", revision, "-T", r'"\0" ++ path ++ "\0"', *chosen).split("\0"))
    with preparation(authority.root, parents, abandon=True) as folder:
        joined = files(folder, "@")
    return sorted(gone & joined - files(authority.root, snapshot))


def take(folder, revision, paths):
    for i in range(0, len(paths), 150):
        jj(folder, "restore", "--from", revision, "--into", "@", "--", *exactly(paths[i : i + 150]), snapshot=True)


def conflicts(folder):
    from factory.landing import merge_resolution

    return merge_resolution.conflicted(folder)


def refuse_conflicts(folder, first, paths):
    # Cleanup deliberately protects conflicted heads. Clear only this disposable
    # preparation before refusing it. The producer still owns the original tree.
    with contextlib.suppress(WriterError):
        jj(folder, "restore", "--from", first, "--into", "@", snapshot=True)
    where = " in " + ", ".join(paths[:8]) if paths else ""
    raise WriterError(f"unresolved conflicts{where}. Settle them before you commit")


HELD = ("its change is made on top of the merge in progress in the working copy, whose other side changes the same part "
        "of the file, so it does not stand on the line alone")
MOVED = ("it was moved, {} to {}, on top of the merge in progress in the working copy, and one end does not stand on the line alone. "
         "The two ends of a move stay together")
HALF = "it was moved, {} to {}, and only one of the two is named. The two ends of a move stay together: name both"


def beside_merge(root, snapshot, parents, own, only):
    """What a merge in progress changes in the named files, as it stands on the line, the merge's first parent.

    The files on disk also hold what the other side changed in them. Committed as they are, that would go in under this
    commit's message. So only the change made on top of the merge is taken, as the older `--only` does (sync.beside).
    Returns a revision to take the files from, and why each file that is held back is. A settled conflict is always held back:
    it belongs to the merge. So is a change that leaves nothing on the line, such as deleting a file of the other side.
    A move is never split (VF-156). With such an end, or with only one end named, it is held back whole: the new file alone
    can hold the other side's text, and jj stops naming the old one. A copy is a new file like any other."""
    moves = [move for move in moves_in(root, snapshot) if set(move) & set(own)]
    with preparation(root, parents, abandon=True) as folder:
        disputed = set(conflicts(folder))
        take(folder, snapshot, list(dict.fromkeys([*own, *(end for move in moves for end in move)])))
        if unresolved := selected(conflicts(folder), only):
            refuse_conflicts(folder, parents[0], unresolved)
        jj(folder, "rebase", "-r", "@", "-d", parents[0], snapshot=True)
        # Keep the independent edits and leave no conflict in the scratch head.
        blocked = conflicts(folder)
        take(folder, parents[0], blocked)
        source = jj(folder, "log", "--no-graph", "-r", "@", "-T", "commit_id", snapshot=True)
        stands = set(changed_in(folder, source)) - disputed - set(blocked)
        held = {path: HELD for path in own if path not in stands}
        for move in moves:
            if why := MOVED if not stands.issuperset(move) else HALF if not set(own).issuperset(move) else None:
                held.update(dict.fromkeys(move, why.format(*move)))
        return source, held


def prepare(services, authority, snapshot, parents, paths, message, *, only=None, session_cut=None):
    for parent in parents:
        authority.guard_candidate(parent, preparing=True)
    with preparation(authority.root, parents) as folder:
        take(folder, snapshot, paths)
        change = jj(folder, "log", "--no-graph", "-r", "@", "-T", "change_id", snapshot=True)
        extra = companions(authority, snapshot, parents, paths, folder, only)
        if session_cut is None:
            description, traced = manifests(services, authority, parents, folder, message, change)
        else:
            # The isolated session rehearsal pins evidence outside the candidate tree.
            description, traced = session_cut(message), []
        traced.extend(extra)
        jj(folder, "describe", "-m", description, snapshot=True)
        candidate, conflict = jj(folder, "log", "--no-graph", "-r", "@", "-T", 'commit_id ++ " " ++ conflict', snapshot=True).split()
        if conflict == "true":
            refuse_conflicts(folder, parents[0], conflicts(folder))
        # With --only, an evidence file can still have its parent's bytes even
        # when the producer's checkout matches the note. Check the frozen tree.
        if extra or any(path.startswith(change_log.ROOT) for path in paths):
            try:
                change_log.validate(authority.call, parents[0], candidate)
            except (ValueError, TypeError, KeyError) as exc:
                raise WriterError(f"invalid change record ({exc}). Check the selected evidence and regenerate the note.") from exc
        # Pin the completed candidate before forgetting the sparse workspace.
        name = "refs/itl/writer/v1/prepared/" + key([candidate, change])
        with authority.lock():
            authority.guard_candidate(candidate, preparing=True)
            authority.call("update-ref", name, candidate)
        return candidate, change, traced


def update_view(root, candidate, snapshot, other_parents):
    import run_common

    destinations = [candidate, *other_parents]
    parents = run_common.working_parents(root)
    if parents == destinations:
        return
    # A producer can edit again while preparation runs. Keep that edit on disk in its original workspace.
    current = jj(root, "log", "--no-graph", "-r", "@", "-T", "commit_id", snapshot=True)
    if snapshot != current:
        raise WriterError("the working copy changed during preparation. The pinned commit and later edits are retained")
    if len(parents) > 1 and not other_parents:
        # The candidate already contains every resolution. Rebasing the merge delta onto it can
        # recreate three-sided conflicts. Select the sibling only while @ is still our snapshot,
        # including jj's last snapshot in this command. An empty selection leaves later edits alone.
        jj(root, "new", f"{candidate} & children(parents(@ & {snapshot}))", snapshot=True)
        # A nonempty merge would otherwise remain visible as a second anonymous head.
        # Keep anything named, shared, pinned or different outside the generated manifests.
        from trace_publication import MANIFEST
        with contextlib.suppress(WriterError):
            if (not jj(root, "log", "-r", snapshot, "--no-graph", "-T", "description")
                    and all(MANIFEST.fullmatch(p) for p in Authority(root).changes(snapshot, candidate))):
                abandon_candidate(root, snapshot, failed=True)
        return
    jj(root, "rebase", "-r", "@", *(arg for dest in destinations for arg in ("-d", dest)), snapshot=True)


def archive_run_records(services, root, missed=None):
    """As soon as a commit is made. The commit stands, whatever happens here."""
    missed = [] if missed is None else missed
    try:
        services.traces.seal_run_records(root / "llm-dlc/loop-summaries", missed)
    except Exception as exc:
        missed.append(f"run records NOT archived yet ({type(exc).__name__}). What is committed stands. "
                      "Keep the affected run records unchanged in place until their archiving is verified: a retry reads only what remains. "
                      "A retry can't be confirmed: commit or sync again in the affected workspace")
        with contextlib.suppress(OSError):
            print(missed[-1], file=sys.stderr)


def commit(services, authority, only, message, explicit=None):
    from factory.landing import landing
    from factory.base.places import watcher_root
    import run_common
    from factory.older.sync_commands.writer import submit
    from factory.landing.writer_checks import Evidence

    root = authority.root
    integration = watcher_root(root).resolve() == root.resolve()
    phase = None if integration else private_phase(root)
    if explicit and phase:
        if "domain" in phase:
            raise WriterError("review pending: commit privately without --submission or --expected. The watcher lands this brief")
        raise WriterError("a proof phase submits through its watcher's scoped landing")
    # A receipt can be visible before the journal. Settle the step before
    # returning that receipt or refreshing the integration checkout.
    if explicit or integration:
        authority.settle_before_retry()
    if explicit and (prior := authority.receipt(explicit["submission"])):
        archive_run_records(services, root)
        if integration:
            with landing.sync_lock(root), contextlib.suppress(WriterError):
                refresh(authority)
        print(json.dumps(prior, sort_keys=True))
        for path in only or ():
            if selected(prior["paths"], [path]):
                print("in the commit: " + path)
        return 0
    operation = commit_origin.Operation.start(root)
    check_sizes(authority, only)
    max_attempts = 3 if (integration and not explicit) else 1
    result = replaced = None
    snapshot = candidate = change = None
    parents = []
    own, held = [], {}
    for attempt_no in range(max_attempts):
        # A merge in progress on the line stays in the working copy. With --only, nothing has to be refreshed for it.
        if (integration and not explicit
                and run_common.working_parents(root)[: 1 if only else None] != [authority.ref(LINE)]):
            with landing.sync_lock(root):
                refresh(authority)
        snapshot, *parents = jj(
            root,
            "log",
            "--no-graph",
            "-r",
            "@",
            "-T",
            'commit_id ++ " " ++ parents.map(|p| p.commit_id()).join(" ")',
            snapshot=True,
        ).split()
        if not parents:
            raise WriterError("working copy has no committed parent")
        expected = explicit["expected"] if explicit else parents[0]
        if integration and expected != authority.ref(LINE):
            if explicit or attempt_no + 1 >= max_attempts:
                raise WriterError(f"stale integration parent {expected}. Current canonical tip is {authority.ref(LINE)}")
            with landing.sync_lock(root):
                refresh(authority)
            continue
        found = changed_in(root, snapshot)
        if len(parents) > 1:
            found += unnamed_deletions(authority, snapshot, parents, found)
        own, source = selected(found, only), snapshot
        if only and len(parents) > 1:
            print(f"the working copy is a merge in progress: this commit goes on its first parent {parents[0][:12]}, and the other side "
                  f"({' '.join(p[:12] for p in parents[1:])}) stays out, uncommitted. Commit the whole merge without --only")
            source, held = beside_merge(root, snapshot, parents, own, only)
            own = [p for p in own if p not in held]
            for path, why in held.items():
                print(f"NOT in the commit: {path}: {why}")
        if explicit and explicit["submission"].startswith("keeper/"):
            from factory.briefs.keeper_receipts import verify_tree

            if not only or not integration or any(path not in only for path in own):
                raise WriterError("keeper admission needs individual files in the default workspace")
            verify_tree(authority, source, only, explicit["submission"].split("/")[-1])
        if only is not None and not own:
            raise WriterError("no path named after --only has a change that a commit could take")
        candidate, change, traced = prepare(services, authority, source, parents[:1] if only else parents, own, message, only=only)
        origin = operation.selected(attempt_no, snapshot, source, own, traced)
        services.operations.note_commit_made(change, services.state.running_session())
        submission = explicit["submission"] if explicit else "commit/" + key([snapshot, own, message])
        # jj diff on a merge shows resolutions alone. Validate the entire incoming change from parent one.
        paths = None if len(parents) > 1 and not only else sorted(set(own + traced))
        if integration or explicit:
            result = submit(services, authority, submission, expected, candidate, paths=paths, replaces=replaced, origin=origin)
            if result["state"] not in ("accepted", "satisfied"):
                if result["state"] == "stale":
                    replaced = result["attempt"]  # the next try has another submission: it is named after its snapshot
                    abandon_candidate(root, candidate)
                    with authority.lock():
                        authority.command("update-ref", "-d", "refs/itl/writer/v1/prepared/" + key([candidate, change]), candidate)
                    if integration and not explicit and attempt_no + 1 < max_attempts:
                        with landing.sync_lock(root):
                            refresh(authority)
                        continue
                print(json.dumps(result, sort_keys=True))
                return 1
        else:
            check = Evidence(authority, services)
            attempt = authority.request(
                submission,
                parents[0],
                candidate,
                paths=paths,
                producer=services.state.running_session(),
                policy=check.policy(candidate),
                phase=phase,
                prepared=True,
                origin=origin,
            )
            # A phase's private commit can be retained before its watcher admits the complete phase.
            result = {"state": "prepared", "submission": submission, "attempt": attempt["attempt"],
                      "candidate": candidate, "integrity": {"status": "pending-admission"}}
        break
    archive_run_records(services, root)
    view_target = (
        authority.ref(LINE)
        if integration and result["state"] == "satisfied"
        else candidate
    )
    if integration:
        with landing.sync_lock(root):
            try:
                update_view(root, view_target, snapshot, parents[1:] if only else [])
            except WriterError as exc:
                try:
                    refresh(authority)
                except WriterError:
                    result["workspaceView"] = {"state": "pending", "reason": str(exc)}
    else:
        try:
            update_view(root, view_target, snapshot, parents[1:] if only else [])
        except WriterError as exc:
            result["workspaceView"] = {"state": "pending", "reason": str(exc)}
    if only and len(parents) > 1:
        result["mergeInProgress"] = parents[1:]
    if result["state"] == "prepared":
        print(f"prepared {change[:12]} in this workspace, awaiting canonical admission and integrity checks")
    else:
        print(f"committed {change[:12]}: {result['state']} on the canonical line")
        if integrity := result.get("evidence", {}).get("integrity"):
            print(f"admission integrity: {integrity['status']}, {integrity['errors']} error(s)")
    for path in only or ():
        if selected(own, [path]):
            print("in the commit: " + path)
    print(json.dumps(result, sort_keys=True))
    if held:
        print(f"the commit {change[:12]} does NOT hold {' '.join(held)}, which had a change: it is still uncommitted in the working "
              "copy. Read the lines above for why", file=sys.stderr)
    return 1 if held else 0


def after_plain_commit(services, authority, transcript, parent, working, missed=None):
    """Trace the producer's exact committed tree. Later working-copy edits keep their original owner."""
    from capture_store import register_activity
    from factory.older.sync_commands.writer import submit
    from factory.landing.writer_checks import Evidence
    from factory.base.places import watcher_root

    source = parent["commit_id"]
    authority.settle_before_retry()
    if authority.ancestor(source, authority.ref(LINE)):
        return archive_run_records(services, authority.root, missed)
    sid = services.traces.sid_of(transcript)
    if sid != services.state.running_session():
        raise WriterError("plain commit activity lacks a matching producer identity")
    register_activity(authority, sid, transcript)
    parents = authority.call("show", "-s", "--format=%P", source).decode().split()
    if not parents:
        raise WriterError("a plain commit needs a checked parent")
    submission = "hook/" + key([source, sid])
    result = authority.receipt(submission)
    if not result:
        paths = authority.changes(parents[0], source)
        candidate, change, traced = prepare(services, authority, source, parents, paths, parent["description"])
        services.operations.note_commit_made(change, sid)
        paths = sorted(set(paths + traced))
        if watcher_root(authority.root) == authority.root.resolve():
            result = submit(services, authority, submission, parents[0], candidate, paths=paths)
            if result["state"] not in ("accepted", "satisfied"):
                raise WriterError("plain commit awaits admission: " + submission)
        else:
            phase = private_phase(authority.root)
            result = authority.request(
                submission,
                parents[0],
                candidate,
                paths=paths,
                producer=sid,
                policy=Evidence(authority, services).policy(candidate),
                phase=phase,
                prepared=True,
            )
    archive_run_records(services, authority.root, missed)
    update_view(authority.root, result["candidate"], working["commit_id"], [])
