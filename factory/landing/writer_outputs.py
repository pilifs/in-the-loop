"""Materialize selected immutable inputs and publish a complete generated file set in one canonical commit."""

import json

from factory.landing.commit_writer import LINE, WriterError, path_scope
import git_objects
from factory.landing import projection_history
from factory.landing.writer_checks import Evidence
from factory.landing.writer_commit import preparation
from factory.landing.writer_workspace import abandon_candidate, jj, refresh


def materialize(authority, revision, paths, destination):
    paths = path_scope(set(str(p) for p in paths))
    if not paths:
        return
    blobs = {}
    for i in range(0, len(paths), 150):
        members = authority.call(
            "--literal-pathspecs", "ls-tree", "-r", "-l", "-z", revision, "--", *paths[i : i + 150]
        )
        for row in filter(None, members.split(b"\0")):
            meta, raw = row.split(b"\t", 1)
            mode, kind, oid, size = meta.decode().split()
            (path,) = path_scope([raw.decode()])
            if mode not in ("100644", "100755") or kind != "blob":
                raise WriterError("registered projection input must be a regular file: " + path)
            blobs.setdefault((oid, int(size)), set()).add((path, mode))
    for oid, size, data in git_objects.blobs(authority.root, list(blobs)):
        if len(data) != size or git_objects.git_blob_id(data, len(oid)) != oid:
            raise WriterError("pinned projection input differs from its Git blob")
        for name, mode in blobs[oid, size]:
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            if mode == "100755":
                target.chmod(0o755)


def publish(authority, services, submission, before, files, message, *, fence=None, manifest=None, reviews=None, projection=None, because=()):
    """`because` are the commits of the line whose landing asked for these files."""
    if result := authority.receipt(submission):
        return result
    paths = path_scope(list(files))
    current = authority.ref(LINE)
    if current != before:
        raise WriterError(
            "generated publication is pending: "
            + json.dumps({"state": "stale", "expected": before, "observed": current, "submission": submission}, sort_keys=True)
        )
    with preparation(authority.root, [before]) as folder:
        for i in range(0, len(paths), 150):
            jj(folder, "sparse", "set", *(arg for name in paths[i : i + 150] for arg in ("--add", name)), snapshot=True)
        for name, data in files.items():
            target = folder / name
            if target.is_symlink() or not target.resolve().is_relative_to(folder.resolve()):
                raise WriterError("generated output leaves its private candidate")
            if data is None:
                target.unlink(missing_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        changed = jj(folder, "diff", "--name-only", snapshot=True).splitlines()
        if set(changed) - set(files):
            raise WriterError("private renderer changed an undeclared output")
        candidate = before
        if changed:
            if projection == "metrics" and message == projection_history.SUBJECT:
                # Inspect the whole snapshot before freezing the message. The requested
                # revision can be older than the direct parent that supplied these bytes.
                try:
                    snapshot = jj(folder, "log", "--no-graph", "-r", "@", "-T", "commit_id")
                except WriterError:
                    snapshot = None  # A missing optional label cannot delay publication.
                if snapshot and projection_history.pure_metrics(authority.root, before, snapshot):
                    message += "\n\n" + projection_history.trailers(before)
            jj(folder, "describe", "-m", message, snapshot=True)
            candidate = jj(folder, "log", "--no-graph", "-r", "@", "-T", "commit_id", snapshot=True)
        evidence = Evidence(authority, services)
        request = authority.request(submission, before, candidate, paths=paths, policy=evidence.policy(candidate), because=because)

        def evaluate(row, satisfied):
            checked = evidence.evaluate(row, satisfied)
            if manifest:
                checked["preparedManifest"] = manifest
            if reviews:
                checked["preparedReviews"] = reviews
            return checked

        result = authority.admit(request["attempt"], evaluate, fence=fence)
    if result["state"] not in ("accepted", "satisfied"):
        if result["state"] == "stale" and candidate != before:
            abandon_candidate(authority.root, candidate)
        raise WriterError("generated publication is pending: " + json.dumps(result, sort_keys=True))
    from factory.landing import landing
    from factory.base.places import watcher_root

    if watcher_root(authority.root).resolve() == authority.root.resolve():
        with landing.sync_lock(authority.root):
            try:
                refresh(authority)
            except WriterError as exc:
                result = {**result, "workspaceView": {"state": "pending", "reason": str(exc)}}
    return result
