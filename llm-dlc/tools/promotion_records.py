"""Durable promotion records, frozen inputs and the release test workspace.

Reads summaries written by either generation of the writer. Release and rehearsal share
the frozen evidence, review formatting, custody checks and bounded summary format here.
"""
from __future__ import annotations

from sync_interfaces import Services
from measure import perf
import artifacts
import git_objects
import zlib
from functools import partial

import gzip
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REMOTE, DEVELOP, MAIN = "origin", "develop", "main"


def jq(s: Services, *args: str) -> subprocess.CompletedProcess:
    """jj without a snapshot of the working copy: nothing uncommitted here is read, recorded or moved."""
    return s.repo.jj("--ignore-working-copy", *args)


def git(s: Services, *args: str, data: bytes | None = None, timeout: float = 120) -> subprocess.CompletedProcess:
    return git_objects.git(s.repo.REPO, *args, data=data, timeout=timeout, meter=perf)


def have(s: Services, sha: str) -> bool:
    return git_objects.has_commit(partial(git, s), sha)

SUMMARY_SCHEMA = "itl-publication-summary/v1"
INVENTORY_SCHEMA = "itl-promotion-inventory/v1"
SUMMARY_MAX = 64 << 10       # a summary in git; more goes to the private inventory
ARTIFACTS = "llm-dlc/artifacts"
WORKSPACE = "promote"
# What a publication record may change: generated records, never a source file. llm-dlc/README.md is in it for
# its generated session table alone (default_run.covers checks that nothing else in it differs).
RECORDS = ("llm-dlc/traces/", "llm-dlc/index.json", ARTIFACTS + "/", "llm-dlc/decisions/", "llm-dlc/README.md")
# Paths a reviewer of the source diff does not page through: records of what ran.
GENERATED = RECORDS + ("verification/results/", "verification/jobs/")
EXAMPLE_RECORDS = re.compile(r"examples/[^/]+/records/")  # an example's replay records: evidence, not source
VERIFIED = ("remote_verified", "missing_input")


def _verification_layout():
    """verification/layout.py: where a job and its result are kept, by id (flat, or under the day it was submitted)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("verification_layout", Path(__file__).resolve().parents[2] / "verification" / "layout.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


layout = _verification_layout()


class Blocked(Exception):
    """The promotion cannot go on, and why. `main` is where it was."""


def utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def promotions(s: Services) -> Path:
    return s.state.STATE / "promotions"


def tree_of(s: Services, commit: str) -> str:
    return git(s, "rev-parse", f"{commit}^{{tree}}").stdout.decode().strip()


def is_record(path: str) -> bool:
    return any(path.startswith(r) if r.endswith("/") else path == r for r in RECORDS)


def is_generated(path: str) -> bool:
    return any(path.startswith(r) if r.endswith("/") else path == r for r in GENERATED) or bool(EXAMPLE_RECORDS.match(path))


# --------------------------------------------------------------------------- the frozen set

_FROZEN: dict[tuple[str, str, str], list[dict]] = {}


def frozen(s: Services, base: str, head: str) -> list[dict]:
    """The commits of `ancestors(head) - ancestors(base)`, newest first, each with its trailers, the jobs whose
    results it added, and what it changed apart from generated records. Between two whole commit ids it is a fact
    of the repository and is listed once a command: the listing counts every changed line of every commit (7 s for
    the 817 commits of 2026-12-02's range), and a promotion asks for it five times."""
    key = (str(s.repo.REPO), base, head)
    if key not in _FROZEN or not (len(base) >= 40 and len(head) >= 40):
        _FROZEN[key] = _frozen(s, base, head)
    return [dict(c) for c in _FROZEN[key]]


def _frozen(s: Services, base: str, head: str) -> list[dict]:
    r = git(s, "log", "--format=%x01%H%x00%P%x00%B%x00", "--numstat", "--no-renames", head, "--not", base, timeout=600)
    if r.returncode:
        raise RuntimeError(f"git log: {r.stderr.decode(errors='replace').strip()[:300]}")
    changes = dict(line.split("\t") for line in jq(s, "log", "--no-graph", "-r", f"{base}..{head}", "-T",
                                                    'commit_id ++ "\\t" ++ change_id ++ "\\n"').stdout.splitlines())
    out = []
    for entry in r.stdout.decode(errors="replace").split("\x01")[1:]:
        sha, parents, message, stat = entry.split("\0", 3)
        files = added = deleted = records = 0
        jobs = set()
        for line in stat.strip().splitlines():
            a, d, path = line.split("\t", 2)
            if (found := layout.result_id_of(path)) and found[1] == "result.json":
                jobs.add(found[0])
            if is_generated(path):
                records += 1
                continue
            files += 1
            added += int(a) if a.isdigit() else 0
            deleted += int(d) if d.isdigit() else 0
        out.append({"commit": sha, "change": changes.get(sha, ""), "summary": message.strip().split("\n", 1)[0],
                    "merge": len(parents.split()) > 1, "files": files, "added": added, "deleted": deleted, "records": records,
                    "jobs": sorted(jobs), "trailers": [[sid, sha256] for sid, sha256 in s.repo.TRAILER_RE.findall(message) if sha256]})
    return out


class WorkspaceLogs:
    """Read-only locations for a frozen promotion, including matching copies outside the manifest's workspace."""

    def __init__(self, s: Services):
        self.roots = list(dict.fromkeys([s.repo.REPO, *s.repo.workspace_roots()]))
        self.trace_dir = s.traces.TRACES.relative_to(s.repo.REPO)
        self.checks = s.state.CheckCache(s.state.Redactor(), trusted=not s.state.full_audit([]))
        self.states = {}
        self._verified_objects = None

    def verified_objects(self):
        """Read the ordinary store's verified gzip names once per preview of an older inventory."""
        if self._verified_objects is None:
            archive = artifacts.Archive()
            try:
                self._verified_objects = {row[0] for row in archive.db.execute(
                    "SELECT digest FROM objects WHERE access='ordinary' AND encoding='gzip' AND state='remote_verified'")}
            finally:
                archive.close()
        return self._verified_objects

    def state(self, root, sid, sha):
        path = root / self.trace_dir / sid / "logs" / (sha + ".jsonl.gz")
        if path in self.states:
            return self.states[path]
        try:
            found = self.checks.digest(path, by_stat=False)
            state = "absent" if found is None else "verified" if found[0] == sha else "damaged"
        except (OSError, EOFError, zlib.error):
            state = "unreadable"
        self.states[path] = state
        return state

    def stored(self, sid, sha):
        return any(self.state(root, sid, sha) == "verified" for root in self.roots)

    def holders(self, sid, sha):
        """(workspaces whose manifest of the session lists the digest, those holding a verified copy, the copies
        rejected and why): a binding and its bytes can be in different places."""
        manifests, copies, rejected = [], [], []
        for root in self.roots:
            path = root / self.trace_dir / sid / "manifest.json"
            manifest = read_json(path)
            if isinstance(manifest, dict) and manifest.get("session_id") == sid and sha in (manifest.get("logs") or {}):
                manifests.append(str(root))
            state = self.state(root, sid, sha)
            if state == "verified":
                copies.append(str(root))
            elif state != "absent":
                rejected.append(f"{root} ({state})")
        return manifests, copies, rejected

    def locate(self, sid, sha, missing_manifest):
        manifests, copies, rejected = self.holders(sid, sha)
        detail = "; workspace manifests listing the digest: " + (", ".join(manifests) or "none")
        detail += "; hash-verified workspace copies: " + (", ".join(copies) or "none")
        if rejected:
            detail += "; rejected copies: " + ", ".join(rejected)
        if missing_manifest:
            detail += "; land a session manifest listing this digest and checkpoint the resulting revision"
        if not copies:
            detail += "; locate or recover a verified copy before upload"
        return detail


def _archive_rows(archive, jobs, sessions, commits, pairs):
    """Select metadata only. Do not materialize the entire journal's receipt bodies."""
    archive._hold_withdrawals()
    rows = []
    verified = set()
    if pairs:
        verified = {tuple(row) for row in archive.db.execute("""
            SELECT n.occurrence,n.digest FROM needs n JOIN objects b
            ON b.digest=n.digest AND b.encoding=n.encoding
            JOIN occurrences o ON o.id=n.occurrence AND o.access=b.access
            WHERE o.kind='trace-log' AND b.access='ordinary' AND b.encoding='gzip'
              AND b.state='remote_verified' AND b.raw_bytes=o.raw_bytes""")}
    for oid, access, kind, state, job, sid, source, size, digest, lost in archive.db.execute("""
            SELECT id,access,kind,state,job,session,source,raw_bytes,
                CASE WHEN kind='trace-log' AND access='ordinary' THEN json_extract(record,'$.raw.sha256') END,
                CASE WHEN state='missing_input' THEN json_extract(record,'$.gap.lost') END
            FROM occurrences WHERE kind NOT LIKE 'promotion-%' AND kind NOT LIKE 'release-%'"""):
        if job in jobs or sid in sessions or source in commits or (sid, digest) in pairs:
            if (sid, digest) in pairs and state == "remote_verified" and (oid, digest) not in verified:
                state = "unverified trace object"
            rows.append({"id": oid, "kind": kind, "access": access, "job": job, "session": sid,
                         "raw": {"bytes": size, "sha256": digest}, "gap": {"lost": lost},
                         "custody": {"state": "pending" if state == "locally_sealed" else state}})
    return rows


def trace_pairs(traces):
    for trace in traces:
        if trace["disposition"] != "withdrawn":
            for field in ("digest", "resealed"):
                if trace.get(field):
                    yield trace, field, (trace["session"], trace[field].removeprefix("sha256:"))


def missing_trace_receipt(sid, digest):
    return f"trace {sid}/{digest} has no verified private trace-log receipt"


def bind_custody(traces, rows, problems):
    """Bind both names to verified ordinary occurrences, even for manifest-only sessions."""
    held = {(r["session"], r["raw"]["sha256"]): r for r in rows
            if r["kind"] == "trace-log" and r["access"] == "ordinary" and r["custody"]["state"] == "remote_verified"}
    for trace, field, pair in trace_pairs(traces):
        if record := held.get(pair):
            trace.setdefault("private", {})[field] = {"occurrence": record["id"], "bytes": record["raw"]["bytes"]}
        else:
            problems.append(missing_trace_receipt(*pair))


def restore_sample(traces):
    """Read back ordinary objects directly from the private store, bypassing cached payloads."""
    pending = sorted((t["private"]["digest"]["bytes"], t["digest"].removeprefix("sha256:"))
                     for t in traces if t["disposition"] == "pending")
    if not pending:
        return []
    reader = artifacts.Reader()
    checked = []
    for length, sha in sorted({pending[0], pending[len(pending) // 2], pending[-1]}):
        try:
            if reader.closed(sha) or artifacts.read_verified(reader.store("ordinary"), artifacts.object_key(sha, "gzip"),
                                                            sha, "gzip", length) != "ok":
                raise Blocked(f"private restore failed for trace {sha}")
        except (artifacts.Unavailable, artifacts.StoreError, OSError) as exc:
            raise Blocked(f"private restore unavailable for trace {sha} ({type(exc).__name__})") from exc
        checked.append(sha)
    return checked


def _failed_attempt(archive, missing, seed_spool=None):
    """A later job can run on a commit of this range with no result yet in Git.

    Only a verified, ordinary result from that exact attempt can explain the gap.
    A preview never fetches. A rehearsal takes a private copy of the same small input.
    """
    rows = archive.db.execute("""
        SELECT r.id, r.job, r.attempt, r.source, r.raw_bytes, o.digest, json_extract(m.record,'$.notes.attemptId')
        FROM occurrences m JOIN occurrences r
          ON r.job=m.job AND r.attempt=m.attempt AND r.source=m.source
        JOIN needs n ON n.occurrence=r.id AND n.digest=json_extract(r.record,'$.raw.sha256')
        JOIN objects o ON o.access=r.access AND o.digest=n.digest AND o.encoding=n.encoding
        WHERE m.id=? AND m.kind='job-outputs' AND m.state='missing_input' AND m.access='ordinary'
          AND r.kind='job-result' AND r.status='complete' AND r.access='ordinary' AND r.state='remote_verified'
          AND o.state='remote_verified' AND o.encoding='gzip' AND o.raw_bytes=r.raw_bytes
    """, (missing,)).fetchall()
    if len(rows) != 1:
        return None
    oid, job, attempt, source, size, digest, token = rows[0]
    if not token or not re.fullmatch("[0-9a-f]{64}", digest) or archive.closed("ordinary", digest, "gzip"):
        return None
    try:
        with gzip.open(archive.object_path("ordinary", digest, "gzip"), "rb") as stream:
            raw = stream.read(size + 1)
        if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
            return None
        receipt = json.loads(raw)
        originals = receipt["originals"]
        if (receipt["id"] != job or receipt["sourceCommit"] != source or receipt["attempt"]["id"] != token
                or originals["attempt"] != attempt or originals["occurrences"]["outputs"] != missing
                or receipt["status"] not in ("failed", "out-of-memory") or receipt["outputs"] != []):
            return None
    except (OSError, EOFError, zlib.error, ValueError, KeyError, TypeError):
        return None
    if seed_spool is not None:
        dest = seed_spool / digest[:2] / (digest + ".gz")
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            dest.write_bytes(gzip.compress(raw, mtime=0))
    return oid


def originals(s: Services, commits: list[dict], rev: str, settle: bool = False, *, traces=None, seed_spool=None) -> dict:
    """What the private archive holds of the frozen set: the occurrences of its jobs, its sessions and its commits,
    by kind and state; those not yet verified off this machine; and the jobs it has nothing of (a gap: collected
    before capture began, or on a machine whose archive this one cannot see). With `settle`, one upload pass is
    made first for what is still pending."""
    jobs = sorted({j for c in commits for j in c["jobs"]})
    sessions = {sid for c in commits for sid, _ in c["trailers"]}
    shas = {c["commit"] for c in commits}
    out = {"jobs": len(jobs), "by_kind": {}, "occurrences": [], "unverified": [], "gaps": []}
    try:
        if artifacts.off() or not (artifacts.home() / "journal.sqlite").exists():
            out["note"] = "capture is switched off here (ITL_ORIGINALS_OFF)" if artifacts.off() else "this machine has no private archive journal"
            return out
        archive = artifacts.Archive()
    except Exception as e:
        out["note"] = f"the private archive could not be read: {type(e).__name__}"
        return out
    try:
        pairs = {pair for _, _, pair in trace_pairs(traces or ())}
        rows = _archive_rows(archive, set(jobs), sessions, shas, pairs)
        if settle and (waiting := [r["id"] for r in rows if r["custody"]["state"] not in (*VERIFIED, "unverified trace object")]):
            # Its own occurrences first, through the spool's one uploader and the host's transfer budget: no pool
            # of its own, and no other transfer's backoff forgotten (until 2026-12-02 it reset every one and ran
            # five passes of eight workers beside whatever else was uploading).
            archive.settle(waiting)
            rows = _archive_rows(archive, set(jobs), sessions, shas, pairs)
        bind_custody(traces or (), rows, out["unverified"])
        # Do not substitute archive evidence for a result included in the frozen Git range.
        if traces is not None:
            for r in rows:
                if (r["kind"] == "job-outputs" and r["job"] not in jobs and r["custody"]["state"] == "missing_input"
                        and r["gap"]["lost"] in (False, 0)):
                    r["absenceReceipt"] = _failed_attempt(archive, r["id"], seed_spool)
    finally:
        archive.close()
    known = {r["id"]: r for r in rows}
    held = {r.get("job") for r in rows}
    results = s.repo.tree_files([(rev, f"{layout.result_rel(j, how)}/result.json") for j in jobs for how in ("flat", "shards")]) if jobs else {}
    reader = None
    empty_failures = set()
    for job in jobs:
        raw = next((r for how in ("flat", "shards") if (r := results.get((rev, f"{layout.result_rel(job, how)}/result.json")))), None)
        try:
            result = json.loads(raw) if raw else {}
            named = (result.get("originals") or {}).get("occurrences") or []
            if result.get("status") in ("failed", "out-of-memory") and result.get("outputs") == [] and isinstance(named, dict):
                empty_failures.add((job, named.get("outputs")))
        except ValueError:
            named = []
        named = list(named.values()) if isinstance(named, dict) else list(named)
        for occurrence in (o for o in named if isinstance(o, str) and o not in known):
            try:  # sealed by another machine: its receipt in the store says whether it is verified
                reader = reader or artifacts.Reader()
                known[occurrence] = reader.receipt(occurrence)
                held.add(job)
            except Exception as e:
                out["unverified"].append(f"{occurrence} (named by the result of job {job}): {str(e)[:160]}")
        if job not in held and not named:
            out["gaps"].append(job)
    for r in sorted(known.values(), key=lambda r: r["id"]):
        state = (r.get("custody") or {}).get("state") or "unknown"
        out["occurrences"].append({"id": r["id"], "kind": r.get("kind"), "job": r.get("job"), "session": r.get("session"),
                                   "state": state, "access": r.get("access"), "bytes": (r.get("raw") or {}).get("bytes")})
        if traces is not None and state == "missing_input":
            if (r.get("kind") == "job-outputs" and ((r.get("job"), r["id"]) in empty_failures or r.get("absenceReceipt"))
                    and (r.get("gap") or {}).get("lost") in (False, 0)):
                out["occurrences"][-1]["absence"] = "failed job reported no outputs"
                if r.get("absenceReceipt"):
                    out["occurrences"][-1]["absenceReceipt"] = r["absenceReceipt"]
            else:
                out["unverified"].append(f"{r['id']} ({r.get('kind')}, unexplained missing input)")
        elif state not in VERIFIED:
            out["unverified"].append(f"{r['id']} ({r.get('kind')}, {state})")
        # An output that a failed job never wrote is no loss, so it is not counted as an input that went missing (VF-130).
        counted = "not_produced" if "absence" in out["occurrences"][-1] else state
        kinds = out["by_kind"].setdefault(r.get("kind") or "unknown", {})
        kinds[counted] = kinds.get(counted, 0) + 1
    return out


_COVERING: dict[tuple, dict | None] = {}


def test_investigations(s: Services, tree: str) -> list[str]:
    """Open investigations on the tested inputs of this tree."""
    sys.path.append(str(s.repo.REPO / "lib" / "tools"))
    import default_run
    return default_run.investigations(tree, s.repo.REPO)


def covering(s: Services, tree: str) -> dict | None:
    """The latest passed default run whose tree covers `tree` (the same, or differing only in files no test reads).
    Asked once a command for a tree and a list of runs: where none covers, every run on record is compared with the
    tree (9 s for the 200 of 2026-12-02), and a promotion asks for its review view and again at its gate. A run
    that ends meanwhile is a longer list, and is asked again."""
    sys.path.append(str(s.repo.REPO / "lib" / "tools"))
    import default_run
    if default_run.investigations(tree, s.repo.REPO):
        return None
    records = default_run.records()
    key = (str(s.repo.REPO), tree, len(records), json.dumps(records[-1], sort_keys=True) if records else None)
    if key not in _COVERING:
        _COVERING[key] = next((record for record in reversed(records) if default_run.covers(record["tree"], tree, s.repo.REPO)), None)
    return _COVERING[key]


# --------------------------------------------------------------------------- the review view

def review(s: Services, state: dict, commits: list[dict], plan: dict, orig: dict, develop: str) -> str:
    """One view of a promotion for whoever reviews it: the source diff by finished change first, then the test
    receipt, open decisions and evidence counts, and where to drill down. Generated records are counted, not listed."""
    base, head = state["base"], state["frozen"]
    later = len(git(s, "rev-list", develop, "--not", head).stdout.split()) if develop != head and have(s, develop) else 0
    lines = [f"# Promotion {state['id']}", "",
             f"`{REMOTE}/{MAIN}` {base[:12]} -> `{DEVELOP}` commit {head[:12]}: {len(commits)} commit(s), frozen. "
             + (f"`{DEVELOP}` is {later} commit(s) further on; they wait for the next promotion." if later else f"`{DEVELOP}` is at this commit."),
             "", "## Source changes, by finished change", ""]
    source = [c for c in commits if c["files"]]
    for c in source[:200]:
        lines.append(f"- `{c['change'][:12] or c['commit'][:12]}` {c['summary']}  (+{c['added']} -{c['deleted']} in {c['files']} file(s)"
                     + (f"; {len(c['jobs'])} job result(s)" if c["jobs"] else "") + ")")
    if len(source) > 200:
        lines.append(f"- ... and {len(source) - 200} more, in the inventory")
    only_records = sum(1 for c in commits if not c["files"] and not c["merge"])
    merges = sum(1 for c in commits if c["merge"])
    exclude = [f":(exclude){p.rstrip('/')}" for p in GENERATED if p != "llm-dlc/README.md"] + [":(exclude,glob)examples/*/records/**"]
    total = git(s, "diff", "--shortstat", base, head, "--", ".", *exclude).stdout.decode().strip()
    lines += ["", f"Together: {total or 'no source file changed'}. {only_records} commit(s) change generated records only "
              f"(traces, job specifications and results, examples' replay records); {merges} merge(s).",
              f"The whole diff: `git diff {base[:12]} {head[:12]} -- . {' '.join(repr(e) for e in exclude[:2])} ...`; one change: `jj show CHANGE`.",
              "", "## Default test run", ""]
    record = covering(s, tree_of(s, head))
    lines.append(f"A passed run covers this tree: tree {record['tree'][:12]}, {record['when']} ({record['tally']})." if record else
                 "No passed run covers this tree yet: the promotion runs the default run in the candidate workspace "
                 "(several minutes, a few GB), and `main` stays where it is unless it passes.")
    decisions = s.decisions.decision_problems(head)
    try:
        proposals = sum(1 for e in s.decisions.load_allowlist().values() if e.get("status") == "proposed")
    except Exception:
        proposals = 0
    lines += ["", "## Decisions", "",
              f"{len(decisions)} redaction decision(s) nobody is recorded as having taken" + (": " + "; ".join(decisions[:5]) if decisions else "")
              + f". {proposals} allow-list proposal(s) open in this checkout: each asks for a redacted value back, and nothing waits for one.",
              "", "## Evidence", "",
              f"Trace logs the frozen commits point at: {len(plan['public'])} public, {len(plan['withdrawn'])} withdrawn, "
              f"{len(plan['upload'])} to upload, {len(plan['missing'])} missing."]
    lines += [f"- MISSING {m}" for m in plan["missing"][:50]]
    if orig.get("note"):
        lines.append(f"Originals: {orig['note']}.")
    else:
        counts = "; ".join(f"{kind} " + ", ".join(f"{n} {state}" for state, n in sorted(states.items()))
                           for kind, states in sorted(orig["by_kind"].items())) or "none recorded"
        lines.append(f"Originals in the private archive, for {orig['jobs']} job(s) and the frozen sessions: {counts}.")
        lines += [f"- NOT VERIFIED {u}" for u in orig["unverified"][:50]]
        if orig["gaps"]:
            lines.append(f"{len(orig['gaps'])} job(s) have no original in the archive (collected before capture began, or elsewhere): "
                         + ", ".join(orig["gaps"][:8]) + (" ..." if len(orig["gaps"]) > 8 else "") + ". They are disclosed as gaps.")
    lines += ["", "Drill down: `python3 llm-dlc/tools/artifacts.py list --job ID` (or `--session`, `--source COMMIT`), "
              "`show ID`, `fetch ID --to DIR`.", ""]
    return "\n".join(lines)


def read_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def candidate_root(s: Services) -> Path:
    if os.environ.get("ITL_PROMOTE_WORKSPACE"):
        return Path(os.environ["ITL_PROMOTE_WORKSPACE"])
    r = jq(s, "workspace", "root", "--name", "default")
    base = Path(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else s.repo.REPO
    return base.with_name(base.name + "-promote")


def candidate_workspace(s: Services, head: str) -> Path:
    """The folder of the jj workspace promotions are built in, made on the first promotion and kept: removing a
    workspace is the user's. It holds no one's work, only what a promotion generates."""
    names = jq(s, "workspace", "list", "-T", 'name ++ "\\n"').stdout.split()
    if WORKSPACE in names:
        r = jq(s, "workspace", "root", "--name", WORKSPACE)
        if r.returncode or not Path(r.stdout.strip()).is_dir():
            raise Blocked(f"the jj workspace `{WORKSPACE}` is listed and its folder is gone: `jj workspace forget {WORKSPACE}` is the user's, then promote again")
        return Path(r.stdout.strip())
    root = candidate_root(s)
    if root.exists() and any(root.iterdir()):
        raise Blocked(f"{root} exists and is not the `{WORKSPACE}` workspace: the candidate is not built over someone's folder")
    print(f"making the candidate workspace {root} (once; later promotions move it)", flush=True)
    # jj makes a workspace only with the asking one's working copy in view: this once it is snapshotted, as any jj
    # command does (no file changes). Every later promotion reads no working copy but the candidate's.
    r = subprocess.run([s.repo.JJ, "--quiet", "--config", "snapshot.max-new-file-size=100MiB", "workspace", "add", "--name", WORKSPACE,
                        "-r", head, str(root)], cwd=s.repo.REPO, capture_output=True, text=True, timeout=1800)
    if r.returncode:
        raise Blocked(f"jj workspace add failed: {r.stderr.strip()[:300]}")
    return root


def summary_problems(doc: dict, size: int) -> list[str]:
    """What keeps a summary out of git: the common fields every kind carries (llm-dlc/publication-summary.schema.json),
    its size, and what it must never hold: a credential's field, a signed or expiring URL."""
    problems = [f"no `{k}`" for k in ("schema", "kind", "id", "source", "evidence", "archive", "disposition", "policy") if k not in doc]
    if doc.get("schema") != SUMMARY_SCHEMA:
        problems.append(f"schema is not {SUMMARY_SCHEMA}")
    if doc.get("disposition") not in ("published", "withheld", "private-only"):
        problems.append("disposition is not one of published, withheld, private-only")
    if size > SUMMARY_MAX:
        problems.append(f"{size:,} bytes, over the {SUMMARY_MAX:,} a summary may be: the detail belongs in the private inventory")
    text = json.dumps(doc).lower()
    for needle in ("x-amz-signature", "x-amz-credential", "secret_access_key", "access_key_id", "authorization"):
        if needle in text:
            problems.append(f"holds `{needle}`")
    return problems


def seal(s, file: Path, kind: str, logical: str, state: dict, wait: bool) -> str:
    """Seal one of the promotion's own records in the private archive, as an ordinary occurrence, and return its id.
    With `wait`, it must be verified in the store before this returns: what `main` is about to depend on is not left
    on this machine only."""
    try:
        if artifacts.off():
            raise Blocked("the private archive is switched off (ITL_ORIGINALS_OFF): a promotion seals its records there")
        archive = artifacts.Archive()
    except Blocked:
        if wait:
            raise
        return ""
    except Exception as e:
        if wait:
            raise Blocked(f"the private archive could not be opened: {type(e).__name__}: {e}")
        return ""
    try:
        record = archive.capture(file, kind, logical, run=state["id"], source={
            "commit": state.get("candidate") or state["frozen"], "tree": state.get("tree"), "base": state["base"], "frozen": state["frozen"]})
        if not wait:
            artifacts.kick()
            return record["id"]
        done = archive.settle([record["id"]])  # first in line, by the one uploader, under the host's budget
        if archive.releasable(record["id"]):
            return record["id"]
        raise Blocked(f"{file.name} is sealed here ({record['id']}) and is not verified in the private archive"
                      + (f": {done['errors'][0][:200]}" if done["errors"] else "") + ". `main` does not move on a record that is on this machine only")
    finally:
        archive.close()


def out_of_bounds(s: Services) -> str | None:
    """Why a writer started as a rehearsal (ITL_REHEARSAL) may not run where it is, or None. Its remote must be a
    folder on this machine, and its CDN and its private store stand-ins: the rehearsal sets all three, and the
    writer does not take its word for it."""
    urls = {git(s, "remote", "get-url", *flag, REMOTE).stdout.decode().strip() for flag in ((), ("--push",))}
    if not all(u and Path(u).is_dir() for u in urls):
        return f"a rehearsal's {REMOTE} is a folder on this machine, and this checkout's is not: nothing was done"
    try:
        cdn = s.traces.cdn_folder()
        if cdn is None:
            return "a rehearsal has a folder for its CDN (LLM_TRACES_CDN), and none is set: nothing was done"
    except RuntimeError as e:
        return str(e)
    if cdn.resolve().parent not in s.repo.REPO.resolve().parents:
        # The variables of a rehearsal, set where they do not belong: this checkout would be promoted to its own remote.
        return "a rehearsal's writer runs in the clean clone its rehearsal made, and this checkout is not that clone: nothing was done"
    if not os.environ.get("ITL_ORIGINALS_STORE", "").startswith("dir:") or not os.environ.get("ITL_ORIGINALS_HOME"):
        return "a rehearsal has a private archive of its own (ITL_ORIGINALS_HOME, ITL_ORIGINALS_STORE=dir:...), and none is set: nothing was done"
    named, state, clone = os.environ.get("ITL_REHEARSAL"), s.traces.rehearsal_state(), s.traces.rehearsal_checkout()
    if not (named and named == state == clone):
        # One rehearsal, all of it: its name, its state folder and its clean clone. A state folder left set alone held
        # the rehearsal's records of logs as public, and a real promotion took them (an independent review, 2026-12-02).
        return (f"a rehearsal's writer is named by its rehearsal (ITL_REHEARSAL: {named or 'not set'}), keeps its state in that rehearsal's "
                f"folder (it is {state or 'not one'}) and runs in its clean clone (this is {clone or 'not one'}): nothing was done")
    return None


def old_promotion(s: Services, ident: str) -> tuple[dict, dict]:
    """(receipt, inventory) of a promotion the earlier writer made, from this machine's record of it."""
    folder = promotions(s) / ident
    try:
        return json.loads((folder / "receipt.json").read_text()), json.loads((folder / "inventory.json").read_text())
    except (OSError, ValueError) as e:
        raise RuntimeError(f"this machine has no record of promotion {ident} ({folder}): {type(e).__name__}. Its inventory is an occurrence "
                           "in the private archive (`artifacts.py list --kind promotion-inventory`), which `fetch` restores") from None
