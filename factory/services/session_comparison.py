"""Recheck an exact redacted commit cut against one ITL hook history. Only aggregate results leave this module."""
from __future__ import annotations

from collections import Counter
from dataclasses import replace
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from engine.python import itl_events, itl_sessions
from factory.base.places import watcher_root
from factory.base.refs import encoded, key
from factory.clients import session_tools

PIN = "itl-session-reference/v1"
NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,47}")
REV = re.compile("[0-9a-f]{10,40}")
DIGEST = re.compile("[0-9a-f]{64}")
LIMIT = 64 * 1024 * 1024
READERS = {"codex": session_tools.codex_cut, "claude-code": session_tools.claude}


class Unavailable(Exception):
    """Fixed diagnostics only. Never include native input, journal rows, paths or command errors."""


def _selected(root, rev, trace):
    import git_objects
    from factory.older import sync

    def read(*args):
        with git_objects.offline():
            result = git_objects.git(root, *args, timeout=15)
        result.check_returncode()
        return result.stdout

    commit, _, message = read("show", "-s", "--format=%H%n%B", "--end-of-options", rev, "--").decode().partition("\n")
    if not commit.startswith(rev) or not re.fullmatch("[0-9a-f]{40}", commit):
        raise Unavailable("expected a unique commit ID")
    trailers = sync.session_trailers(message)
    if not trailers:
        raise Unavailable("no session trace on this commit")
    if trace is None and len(trailers) != 1:
        raise Unavailable(f"{len(trailers)} traces on this commit, select one with --trace NUMBER")
    number = 1 if trace is None else trace
    if type(number) is not int or not 1 <= number <= len(trailers):
        raise Unavailable("no such trace on this commit")
    sid, digest = trailers[number - 1]
    if not re.fullmatch("[a-zA-Z0-9_-]{1,128}", sid) or not DIGEST.fullmatch(digest):
        raise Unavailable("trace lacks an exact session and log digest")
    path = f"llm-dlc/traces/{sid}/manifest.json"
    if not read("ls-tree", commit, "--", path).startswith(b"100644 blob "):
        raise Unavailable("trace manifest missing at the selected commit")
    manifest = json.loads(read("cat-file", "blob", f"{commit}:{path}"))
    log, entry = manifest["log"], manifest["logs"][digest]
    if (manifest["schema"] != "llm-trace-manifest/v1" or manifest["session_id"] != sid
            or manifest["redaction_policy"] != sync.REDACTION_POLICY
            or log["sha256"] != digest or log["stream"] != sid or not DIGEST.fullmatch(log["cutId"])
            or any(log[k] != entry[k] for k in ("cutId", "generation", "stream", "bytes", "lines"))
            or any(row.get("withdrawn") or row.get("resealed") for row in (log, entry))):
        raise Unavailable("expected a current-policy, unwithdrawn primary cut with matching bindings")
    if not (type(log["bytes"]) is int and 0 < log["bytes"] <= LIMIT
            and type(log["lines"]) is int and 0 < log["lines"] <= 100_000):
        raise Unavailable("select a nonempty cut within 64 MiB and 100000 rows")
    client = manifest["client"]["tool"]
    if client not in READERS:
        raise Unavailable("only Codex and Claude Code cuts have comparable readers")
    return commit, number, sid, client, log


def _permitted(root, sid, digest):
    """Recheck current local restrictions even on a historical read. Never seek replacement bytes."""
    import artifacts
    import held_results
    import promotion
    from factory.older import sync

    if (artifacts.off() or artifacts.TraceClosures().closed(digest, strict=True)
            or held_results.before_an_upload(root, sid)):
        raise Unavailable("capture unavailable or held")
    services = sync.services()
    services = replace(services, repo=replace(services.repo, REPO=Path(root)))
    local = promotion.publications(services).get((sid, "sha256:" + digest), {})
    release = promotion.released(services, read_only=True).get((sid, digest), {})
    if any(row.get("disposition") not in (None, "public") for row in (local, release)):
        raise Unavailable("capture withdrawn or superseded")


def _snapshot(sid, client, log):
    import capture_store
    from factory.older import sync

    restored = capture_store.CaptureStore().restore(sid, log["sha256"], log["cutId"])
    if not restored:
        raise Unavailable("the sealed redacted cut is unavailable locally")
    cut, data = restored
    if (cut["schema"] != capture_store.FORMAT or cut["session"] != sid or not cut["segments"]
            or any(cut[k] != log[k] for k in ("stream", "generation", "sha256", "bytes", "lines"))
            or len(data) != log["bytes"] or not data.endswith(b"\n") or data.count(b"\n") != log["lines"]
            or sha256(data).hexdigest() != log["sha256"]):
        raise Unavailable("sealed cut differs from its manifest")
    snapshot = READERS[client](sid, map(json.loads, io.BytesIO(data)))
    if client == "claude-code":
        # Only the Claude cut retains its native framing. Exercise resume on these exact verified
        # bytes without opening another source or recording a second reference.
        scope = dict(stream=log["stream"], generation=log["generation"], policy=f"redacted/v{sync.REDACTION_POLICY}")
        try:
            prefix = itl_sessions.read_jsonl("claude", sid, data[:len(data) // 2], **scope)
            resumed = itl_sessions.read_jsonl("claude", sid, data, previous=prefix, **scope)
        except itl_sessions.ReadGap:
            raise Unavailable("cannot resume the sealed Claude cut within the reader bounds") from None
        if (resumed.offset != len(data) or resumed.pending_bytes or resumed.sha256 != log["sha256"]
                or resumed.snapshot != snapshot):
            raise Unavailable("resumed Claude cut differs from the full read")
    return snapshot


def _journal(root, workspace, session, head):
    if workspace == "default":
        folder = watcher_root(root)
    else:
        from run_common import jj
        place = jj(root, "workspace", "root", "--name", workspace, snapshot=False)
        if place.returncode or not place.stdout.strip():
            raise Unavailable("hook workspace unavailable")
        folder = Path(place.stdout.strip())
    if head is None:
        # A current show can drain the live hook queue. Pin first, then read history only.
        head = subprocess.check_output(["itl", "impact", "--head"], cwd=folder, timeout=20,
                                       stdin=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True).strip()
    if not DIGEST.fullmatch(head):
        raise Unavailable("invalid journal head")
    report = itl_events.Events(folder, timeout=30).tools(session, at=head)
    if report.get("head") != head or report.get("session") != session:
        raise Unavailable("tool report does not match this journal head and session")
    return report


def summarize(snapshot, report):
    """Commit to the full comparison, including individual outcomes and positions, before reducing it."""
    result = itl_sessions.compare(snapshot, report)
    paired = sum(t["state"] in ("partial", "agree") for t in result["tools"])
    gaps = Counter(g["why"] for g in result["gaps"])
    summary = dict(client=snapshot.client, rows=snapshot.rows, paired=paired, counts=result["counts"], gaps=dict(gaps),
                   helperTools=sum(g.get("tools", 0) for g in result["gaps"]),
                   reportedFailures=sum(o.status == "failed" for o in snapshot.observations))
    return dict(summary=summary, comparison=key(result), report=key(report))


def observe(root, rev, *, trace=None, workspace="default", at=None):
    """Select once. Keep all exceptions containing private material behind this boundary."""
    if not isinstance(rev, str) or not REV.fullmatch(rev):
        raise Unavailable("use a Git commit ID of 10 to 40 lowercase hex digits")
    if not isinstance(workspace, str) or not re.fullmatch("[A-Za-z0-9][A-Za-z0-9_.-]{0,100}", workspace):
        raise Unavailable("invalid workspace name")
    if at is not None and (not isinstance(at, str) or not DIGEST.fullmatch(at)):
        raise Unavailable("use the complete journal head with --at")
    step = "read the pinned commit and manifest"
    try:
        revision, number, sid, client, log = _selected(root, rev, trace)
        step = "verify current capture restrictions"
        _permitted(root, sid, log["sha256"])
        step = "restore the exact local redacted cut"
        snapshot = _snapshot(sid, client, log)
        step = "read the pinned hook journal with itl"
        report = _journal(root, workspace, snapshot.session, at)
        step = "compare the supplied records"
        answer = summarize(snapshot, report)
        step = "recheck capture restrictions"
        _permitted(root, sid, log["sha256"])
        return dict(schema=PIN, revision=revision, trace=number, workspace=workspace, head=report["head"], **answer)
    except Unavailable:
        raise
    except Exception:
        raise Unavailable("could not " + step) from None


def directory(root):
    """Workers share the repository's private references across jj workspaces."""
    from factory.base.pairing import common_dir
    from factory.base.problem import Problem

    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    try:
        common = common_dir(root)
    except Problem as exc:
        raise Unavailable(str(exc)) from None
    checkout = [Path(root).resolve(), common]
    if common.name == ".git":
        checkout.append(common.parent)
    if not state.is_absolute() or any(state.resolve().is_relative_to(folder) for folder in checkout):
        raise Unavailable("the session reference directory must be outside the checkout")
    return state / "in-the-loop/session-checks" / key(str(common))


def _path(root, name):
    if not NAME.fullmatch(name):
        raise Unavailable("use a short lowercase reference name with letters, digits, underscores or dashes")
    return directory(root) / (name + ".json")


def names(root):
    return sorted(p.stem for p in directory(root).glob("*.json"))


def pin(root, name, rev, **options):
    """A create-only local reference. No input rows, report bodies or session handles."""
    dest = _path(root, name)
    if dest.exists() or dest.is_symlink():
        raise Unavailable("reference already exists, use a new name for a new comparison")
    reading = observe(root, rev, **options)
    if not reading["summary"]["paired"]:
        raise Unavailable("no paired operations to pin, check the trace and workspace")
    dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    record = dict(name=name, **reading)
    with tempfile.NamedTemporaryFile(dir=dest.parent) as tmp:
        tmp.write(encoded(dict(reference=record, digest=key(record))).encode())
        tmp.flush()
        os.fsync(tmp.fileno())
        try:
            os.link(tmp.name, dest)
        except FileExistsError:
            raise Unavailable("reference already exists, use a new name for a new comparison") from None
    return reading


def check(root, name):
    path = _path(root, name)
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 16384:
            raise ValueError
        data = json.loads(path.read_bytes())
        before = data["reference"]
        if (before["schema"] != PIN or before["name"] != name or data["digest"] != key(before)
                or not re.fullmatch("[0-9a-f]{40}", before["revision"]) or not DIGEST.fullmatch(before["head"])
                or not DIGEST.fullmatch(before["report"]) or not DIGEST.fullmatch(before["comparison"])
                or not isinstance(before["workspace"], str) or type(before["trace"]) is not int or before["trace"] < 1
                or type(before["summary"]["paired"]) is not int or before["summary"]["paired"] < 1):
            raise ValueError
    except (OSError, KeyError, ValueError, TypeError, RecursionError):
        raise Unavailable("missing or damaged session reference") from None

    current = observe(root, before["revision"], trace=before["trace"], workspace=before["workspace"], at=before["head"])
    if current["report"] != before["report"]:
        raise Unavailable("the tool report changed at the pinned head, inspect the ITL reader")
    if key(dict(name=name, **current)) == data["digest"]:
        return current, None
    # Show changes to known counters only. Never echo strings read from the local reference.
    try:
        deltas = {}
        for group, fields in (("counts", ("agree", "partial", "conflict", "hook-only", "native-only")),
                              ("gaps", (*itl_sessions.NATIVE_GAPS, "capture-gap", "subagent-turn",
                                        "inconsistent-hook-ends", "empty-snapshot"))):
            for field in fields:
                old = before["summary"][group].get(field, 0)
                if type(old) is not int:
                    raise ValueError
                if delta := current["summary"][group].get(field, 0) - old:
                    deltas[field] = delta
        for field in ("helperTools", "reportedFailures"):
            old = before["summary"].get(field, 0)
            if type(old) is not int:
                raise ValueError
            if delta := current["summary"].get(field, 0) - old:
                deltas[field] = delta
    except (KeyError, TypeError, ValueError, AttributeError):
        raise Unavailable("damaged comparison counters") from None
    return current, deltas
