"""Check a pinned submission against its checked parent and seal the newly referenced cuts."""

from __future__ import annotations

import contextlib
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import sys

import artifacts
import checkpoint
from factory.base import area_map, layout
from factory.base.places import scratch
from factory.landing import change_log
from factory.landing.commit_writer import BASE, ChecksRefused, WriterError, key
from repo_context import LEGACY_TRACES
from trace_publication import MANIFEST, CUT_FACTS


SHA = re.compile(r"[0-9a-f]{64}")


_COMPARE = """
import importlib, json, sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
deprecation = importlib.import_module(sys.argv[1])
report = deprecation.check(Path(sys.argv[2]), *sys.argv[3:])
print(json.dumps([report, deprecation.lines(report)]))
"""


def _deprecations(authority, old, new, changed):
    """Even the integration working copy can have edits to the checker beside a partial commit."""
    from factory.landing.writer_outputs import materialize

    # The restructure moves both (base/layout.py). The commit after a move finds them at the new place.
    folders, checkers = layout.places("factory/deprecations"), layout.places("factory/base/deprecation.py")
    homes = [path.rpartition("/")[0] + "/" for path in checkers]
    regular = ("100644", "100755")

    def modes(revision, *paths):
        rows = authority.call("ls-tree", "-z", revision, "--", *folders, *paths).decode().split("\0")
        return {name: meta.split()[0] for row in rows if row for meta, name in [row.split("\t", 1)]}

    def real(revision, found):
        """The checker itself. A name left behind at the old place only forwards. Of two real ones neither is chosen."""
        at = [path for path in checkers if found.get(path) in regular
              and not area_map.MOVED.match(authority.call("cat-file", "blob", f"{revision}:{path}").decode(errors="replace"))]
        if len(at) > 1:
            raise WriterError(f"two deprecation checkers at {revision}: {' and '.join(at)}")
        return at[0] if at else None

    prior = modes(old, *homes)
    ruled = any(folder in prior for folder in folders)
    if not ruled and not any(p == folder or p.startswith(folder + "/") for p in changed for folder in folders):
        return {}
    if checker := real(old, prior):
        home, _, name = checker.removesuffix(".py").rpartition("/")
        # Select the code from the admitted parent only. Neither revision under review
        # nor the caller's checkout is on the isolated interpreter's import path.
        with scratch("deprecations-") as tmp:
            materialize(authority, old, [p for p, mode in prior.items() if p.rpartition("/")[0] == home and p.endswith(".py") and mode in regular],
                        Path(tmp))
            try:
                result = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", _COMPARE, f"{home.replace('/', '.')}.{name}",
                                         str(authority.root.resolve()), old, new], cwd=tmp, check=True,
                                        capture_output=True, stdin=subprocess.DEVNULL, timeout=60)
                report, lines = json.loads(result.stdout)
            except (subprocess.SubprocessError, ValueError) as exc:
                raise WriterError(f"could not run the deprecation checker at {old}") from exc
    elif ruled or any(path in prior for path in checkers):
        raise WriterError(f"missing deprecation checker at {old}")
    else:
        # The first installation has neither an admitted checker nor any rules.
        from factory.base import deprecation
        report = deprecation.check(authority.root, old, new)
        lines = deprecation.lines(report)
    if not report["ok"]:
        raise ChecksRefused("candidate refused: " + " | ".join(lines), deprecations=report)
    if not checker or not set(checkers).isdisjoint(changed):
        current = modes(new, *checkers)
        if not real(new, current) and any(folder in current for folder in folders):
            raise WriterError(f"active deprecation rules need a regular {checker or checkers[0]} at {new}")
    return {"deprecations": report}


def _in_scope(path, scope):
    """Match a whole path or a parent directory, never a partial component."""
    while path:
        if path in scope:
            return True
        path = path.rpartition("/")[0]
    return False


class Evidence:
    def __init__(self, authority, services, *, producer_root=None, preview=False):
        self.authority, self.s = authority, services
        self.preview = preview
        self.producer_root = Path(producer_root or authority.root)
        self.binding_index = authority.baseline().get("bindingIndex") if authority.ref(BASE) else None

    def indexed(self, revision):
        if not self.binding_index:
            return {}
        result = json.loads(self.authority.call("cat-file", "blob", revision + ":" + self.binding_index))
        if not isinstance(result, dict) or any(
            not isinstance(k, str)
            or not isinstance(v, list)
            or any(not isinstance(h, str) or not SHA.fullmatch(h) for h in v)
            for k, v in result.items()
        ):
            raise WriterError("invalid immutable binding index at " + revision)
        return result

    def policy(self, candidate):
        redact = self.s.state.Redactor(at=candidate)
        return key(
            [
                checkpoint.POLICY,
                checkpoint.MAX_BLOB,
                checkpoint.OPENED_MAX,
                self.s.state.REDACTION_POLICY,
                redact.fingerprint(),
                sorted(redact.approved_ids()),
                sorted(redact.reviewed),
            ]
        )

    def manifest(self, revision, session):
        if not re.fullmatch(r"[A-Za-z0-9_-]+", session):
            raise WriterError("invalid trace session identifier")
        for directory in ("llm-dlc/traces", *LEGACY_TRACES):
            path = f"{directory}/{session}/manifest.json"
            # Distinguish an absent path from a damaged or unreadable object.
            if self.authority.call("ls-tree", "-z", revision, "--", path):
                doc = json.loads(self.authority.call("cat-file", "blob", f"{revision}:{path}"))
                if not isinstance(doc, dict) or doc.get("session_id", session) != session:
                    raise WriterError(f"invalid manifest for {session} at {revision}")
                return doc
        return {"logs": {h: {} for h in self.indexed(revision).get(session, [])}} if self.binding_index else {}

    def bindings(self, old, new, commits, paths):
        changed = {m[1] for p in paths if (m := MANIFEST.fullmatch(p))}
        if self.binding_index and self.binding_index in paths:
            prior, after = self.indexed(old), self.indexed(new)
            changed.update(s for s in set(prior) | set(after) if prior.get(s) != after.get(s))
        wanted, links, seen = {}, [], {}
        for commit, description in checkpoint.messages(self.s, commits):
            for session, digest in self.s.repo.session_trailers(description):
                if digest:
                    wanted.setdefault((session, digest), commit)
                else:
                    links.append({"session": session, "commit": commit})
        for session in sorted(changed):
            before = self.manifest(old, session).get("logs", {})
            current = seen[session] = self.manifest(new, session)
            logs = current.get("logs", {})
            for name in before.keys() - logs.keys():
                raise WriterError(f"missing prior binding {session} {name} at {new}. The manifest producer owns repair")
            for digest in logs.keys() & before.keys():
                for field in CUT_FACTS:
                    prior = before[digest].get(field)
                    if prior is not None and logs[digest].get(field) != prior:
                        raise WriterError(f"changed prior {field} binding {session} {digest} at {new}")
                if logs[digest].get("cutId") and not before[digest].get("cutId"):
                    wanted.setdefault((session, digest), new)
            for digest in logs.keys() - before.keys():
                wanted.setdefault((session, digest), new)
            named = [current.get("log") or {}, *((row.get("log") or {}) for row in current.get("subagents", []))]
            if any(item.get("sha256") and item["sha256"] not in logs for item in named):
                raise WriterError(f"manifest {session} names a cut missing from its log inventory at {new}")
        bindings = []
        for (session, digest), commit in sorted(wanted.items()):
            if not SHA.fullmatch(digest):
                raise WriterError(f"invalid trace digest in manifest {session} at {new}")
            if session not in seen:
                seen[session] = self.manifest(new, session)
            row = seen[session].get("logs", {}).get(digest)
            if not isinstance(row, dict):
                raise WriterError(
                    f"missing binding at {new} for member {commit}, session {session}, digest {digest}. "
                    "The manifest producer must land its binding"
                )
            bindings.append((session, digest, row, seen[session].get("redaction_policy")))
        return bindings, links

    def custody(self, archive, session, digest, row, policy, candidate):
        if row.get("withdrawn"):
            # The private retention procedure records a restricted snapshot and its source digest.
            found = archive.db.execute(
                """SELECT id FROM occurrences WHERE session=? AND access='restricted'
                AND kind='withheld-log' AND status='complete' AND state='remote_verified' ORDER BY id DESC""",
                (session,),
            )
            for (occurrence,) in found:
                checked = archive.db.execute(
                    """SELECT event FROM events WHERE subject=? AND detail=? AND event IN
                    ('checking snapshot restore','verified snapshot restore') ORDER BY n DESC LIMIT 1""",
                    (occurrence, digest),
                ).fetchone()
                if checked and checked[0] == "verified snapshot restore":
                    return {
                        "session": session,
                        "sha256": digest,
                        "bytes": row.get("bytes"),
                        "policy": policy,
                        "occurrence": occurrence,
                        "access": "restricted",
                        "disposition": "withheld",
                    }
            raise WriterError(f"missing restricted custody for withheld {session} {digest}")
        if row.get("cutId"):
            from capture_store import CaptureStore

            if archive.closed("ordinary", digest, "gzip"):
                raise WriterError(f"ordinary custody is closed for {session} {digest}")
            try:
                # Restore verifies every segment, the digest and the byte count.
                # A custody receipt needs only the descriptor.
                restored = CaptureStore().restore(session, digest, row["cutId"], return_plain=False)
            except (OSError, sqlite3.Error) as exc:
                raise WriterError(
                    f"local capture custody unavailable for {session} {digest} ({type(exc).__name__})"
                ) from exc
            if (not restored or row.get("bytes") != restored[0]["bytes"]
                    or any(k in row and row[k] != restored[0].get(k) for k in ("stream", "generation"))):
                raise WriterError(f"missing verified segment custody for {session} {digest}")
            return {
                "session": session,
                "sha256": digest,
                "bytes": restored[0]["bytes"],
                "policy": policy,
                "cutId": row["cutId"],
                "stream": restored[0]["stream"],
                "access": "ordinary",
                "disposition": "pending",
            }
        path = archive.object_path("ordinary", digest, "gzip")
        if not path.is_file():
            path = self.producer_root / "llm-dlc" / "traces" / session / "logs" / (digest + ".jsonl.gz")
        try:
            if self.preview:
                length = archive.check_log(path, digest)
                if row.get("bytes") not in (None, length):
                    raise WriterError(f"trace custody length differs from the binding {session} {digest}")
                return None  # A preview produces no custody receipt.
            record = archive.seal_log(
                path, digest, f"traces/{session}/{digest}.jsonl", session=session, source={"commit": candidate}
            )
        except (artifacts.ManifestError, OSError, sqlite3.Error) as exc:
            raise WriterError(
                f"local trace custody blocked for {session} {digest} ({type(exc).__name__}). "
                "The producer retains the cut until custody succeeds"
            ) from exc
        if not record or record.get("status") != "complete":
            raise WriterError(f"local trace custody unavailable for {session} {digest}")
        raw = record["raw"]
        if raw["sha256"] != digest or row.get("bytes") not in (None, raw["bytes"]):
            raise WriterError(f"trace custody length or digest differs from the binding {session} {digest}")
        return {
            "session": session,
            "sha256": digest,
            "bytes": raw["bytes"],
            "policy": policy,
            "occurrence": record["id"],
            "access": "ordinary",
            "disposition": "pending",
        }

    def evaluate(self, request, satisfied):
        old, new = request["before"], request["candidate"]
        if self.policy(new) != request["policy"]:
            raise WriterError("scanner policy changed. Prepare a linked attempt with the current policy")
        if satisfied:
            return {"bindings": [], "checkedBase": old, "alreadyReachable": True,
                    "integrity": {"status": "already-reachable", "errors": 0}}
        issues = checkpoint.altered_view(self.s)
        if issues:
            raise WriterError("altered repository view: " + ", ".join(issues))
        changed = self.authority.changes(old, new)
        # A full submission names every changed file. Avoid a pairwise scan.
        scope = set(request["paths"])
        outside = [p for p in changed if not _in_scope(p, scope)]
        if outside:
            raise WriterError("outside submitted scope: " + ", ".join(outside[:8]))
        commits, blobs = checkpoint.outgoing(self.s, new, [old])
        try:
            change_log.validate(self.authority.call, old, new)
        except (ValueError, TypeError, KeyError) as error:
            raise WriterError(f"candidate refused: invalid change record ({error})") from error
        redact = self.s.state.Redactor(at=new)
        problems, stats = checkpoint.scan(self.s, redact, commits, blobs, new, [old], landing_root=self.authority.root)
        problems.extend(self.s.decisions.decision_problems(new))
        if problems:
            raise WriterError("candidate refused: " + " | ".join(problems[:8]))
        checks = _deprecations(self.authority, old, new, changed)
        bindings, legacy = self.bindings(old, new, commits, changed)
        receipts = []
        if bindings:
            if artifacts.off():
                raise WriterError("required local trace custody is switched off")
            with contextlib.closing(artifacts.LogPreview() if self.preview else artifacts.Archive()) as archive:
                receipts = [self.custody(archive, *b, new) for b in bindings]
        integrity = {"status": "passed", "errors": 0, "commits": len(commits), "bindings": len(receipts)}
        if self.preview:
            return {"integrity": integrity, **checks}
        return {
            "checkedBase": old,
            "integrity": integrity,
            **checks,
            "candidate": new,
            "tree": request["tree"],
            "exposure": stats,
            "bindings": receipts,
            "legacyLinks": legacy,
            "changedPaths": changed,
        }


def _same_manifest(authority, revision, original, path):
    """A rebase may change the parent but must preserve the exact manifest delta."""
    for suffix in ("", "^1"):
        if (authority.call("ls-tree", "-z", revision + suffix, "--", path)
                != authority.call("ls-tree", "-z", original + suffix, "--", path)):
            return False
    return True


def _prepared_predecessors(authority, revision, pins):
    from factory.landing.writer_workspace import jj

    # The evolution log also follows squashes. Do not borrow another
    # change's pin, even if it introduced the same session.
    history = jj(authority.root, "evolog", "--no-graph", "-r", revision,
                 "-T", 'commit.commit_id() ++ " " ++ commit.change_id() ++ "\n"')
    changes = dict(line.split() for line in history.splitlines())
    return [old for old, change in changes.items() if old in pins and change == changes.get(revision)]


def prepared_cuts(services):
    """Unadmitted cuts from pinned producers reachable in this private working copy."""
    from factory.base.places import watcher_root
    import run_common
    from factory.landing.commit_writer import LINE, PREFIX
    from factory.landing.writer_workspace import configured

    root = services.repo.REPO
    authority = configured(root)
    if not authority or watcher_root(root) == root.resolve() or authority.mode()["mode"] != "active":
        return {}
    tip = authority.ref(LINE)
    parents = run_common.working_parents(root)
    private = set(authority.call("rev-list", *parents, "--not", tip).decode().split())
    if not private:
        return {}
    pins = set(authority.call("for-each-ref", "--format=%(objectname)", PREFIX + "prepared/").decode().split())
    selected = private & pins
    if pins and private - pins:
        # Check only simple rewrites that touch trace files. A merge is
        # responsible for resolving its manifests through the normal writer.
        selected.update(authority.call("rev-list", "--min-parents=1", "--max-parents=1", *parents,
                                       "--not", tip, "--", "llm-dlc/traces").decode().split())
    evidence = Evidence(authority, services)
    found = {}
    for revision in sorted(selected):
        predecessors = None
        before = authority.call("rev-parse", revision + "^1").decode().strip()
        for path in authority.changes(before, revision):
            if match := MANIFEST.fullmatch(path):
                if revision not in pins:
                    if predecessors is None:
                        predecessors = _prepared_predecessors(authority, revision, pins)
                    if not any(_same_manifest(authority, revision, old, path) for old in predecessors):
                        continue
                session = match[1]
                current = evidence.manifest(revision, session).get("logs", {})
                prior = evidence.manifest(before, session).get("logs", {})
                for sha, row in current.items():
                    if row.get("cutId") and not prior.get(sha, {}).get("cutId"):
                        found.setdefault(session, {})[sha] = row
    # A merge keeps an admitted cut. A legacy digest without a cut ID still
    # needs its first binding checked, just as in Evidence.bindings.
    for session in found:
        admitted = evidence.manifest(tip, session).get("logs", {})
        for sha in found[session].keys() & admitted.keys():
            if admitted[sha].get("cutId"):
                del found[session][sha]
    return {session: cuts for session, cuts in found.items() if cuts}


def verified_cut(session, digest, row):
    from capture_store import CaptureStore

    held = CaptureStore().restore(session, digest, row["cutId"])
    if (not held or len(held[1]) != row.get("bytes")
            or any(held[0].get(k) != row.get(k) for k in ("stream", "generation"))):
        raise WriterError(f"missing or inconsistent segment custody for {session} {digest}")
    return held[1]
