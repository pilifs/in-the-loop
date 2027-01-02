"""Tool-tier integration tests: writer ledger, checkpoints, data dependencies, live hook, CLI, and independent progress."""

from __future__ import annotations

import contextlib
import json
import os
import threading
from unittest.mock import patch
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent.parent
for _p in (TOOLS_DIR, REPO_ROOT / "lib" / "tools", REPO_ROOT / "jobs", REPO_ROOT / "verification"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

os.environ.setdefault("ITL_ORIGINALS_OFF", "1")

from cost_tier import cost  # noqa: E402
from build.checks.own_git import setUpModule  # noqa: E402, F401
from factory.landing import commit_writer  # noqa: E402
import review_findings  # noqa: E402
from viewer_export import (  # noqa: E402
    LiveDgramReceiver,
    LivePublisher,
    LiveStore,
    Outbox,
    RecordsEngine,
    RecordsStore,
    SourceInputs,
    live,
    new_epoch,
    read_pinned_bundle,
    readers,
    wire,
)
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))


@contextlib.contextmanager
def _socket_folder():
    """A temporary folder, and a socket in it by its name alone. A socket's path can have 107 characters on Linux, and a
    long TMPDIR takes them all. So this folder is the working directory. What the test starts has to run in it too."""
    with tempfile.TemporaryDirectory() as td, contextlib.chdir(td):
        yield Path(td), Path("live.sock")


def _git(repo: Path, *args: str) -> str:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "Test Author",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Test Author",
        "GIT_COMMITTER_EMAIL": "test@example.com",
        "GIT_OPTIONAL_LOCKS": "0",
    }
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        text=True,
        capture_output=True,
        check=True,
        env=env,
    )
    return proc.stdout.strip()


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _commit(repo: Path, message: str, *, date: str = "2026-12-09T12:00:00Z") -> str:
    _git(repo, "add", "-A")
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "Test Author",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Test Author",
        "GIT_COMMITTER_EMAIL": "test@example.com",
        "GIT_AUTHOR_DATE": date,
        "GIT_COMMITTER_DATE": date,
        "GIT_OPTIONAL_LOCKS": "0",
    }
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", message],
        text=True,
        capture_output=True,
        check=True,
        env=env,
    )
    return _git(repo, "rev-parse", "HEAD")


def _admit_commit(authority: commit_writer.Authority, before: str, after: str, submission: str) -> dict:
    paths = authority.changes(before, after)
    req = authority.request(submission, before, after, paths=paths, attempt=f"att-{submission}")
    ev = {
        "checkedBase": before,
        "integrity": {"status": "passed", "errors": 0},
        "candidate": after,
        "tree": req["tree"],
        "exposure": {},
        "bindings": [],
        "legacyLinks": [],
        "changedPaths": paths,
    }
    res = authority.admit(req["attempt"], lambda _r, _sat: ev)
    with authority.ledger() as ledger:
        authority.reconcile(ledger)
    return res


def _emit_checkpoint(authority: commit_writer.Authority, before: str, after: str) -> dict:
    repo = authority.baseline()["repository"]
    cmd_id = commit_writer.key([repo, "RequestCheckpoint", before, after])
    with authority.ledger() as ledger:
        return ledger.fact(
            repo,
            "DevelopCheckpointPublished",
            "remote/origin/develop",
            cmd_id,
            {"before": before, "after": after, "receiptSha256": "c" * 64},
        )


def _make_sample_review(url: str, parent_sha: str, fix_sha: str, *, obs_fix: str = "wrong", statement: str = "Rejects negative input") -> dict:
    review = {
        "schema": "project-pr-review/v1",
        "workflow": "Proof Workflow",
        "url": url,
        "kind": "landed",
        "state": "reported",
        "summary": "Review of bounds fix",
        "revisions": {"parent": parent_sha, "fix": fix_sha},
        "claims": [
            {
                "id": "c1",
                "role": "Intent",
                "statement": "Preserves valid range.",
                "sides": {
                    "parent": {"kind": "finite original JVM", "conclusion": "matched"},
                    "fix": {"kind": "formal proof", "conclusion": "established"},
                },
            },
            {
                "id": "c2",
                "role": "Remaining defect",
                "statement": statement,
                "sides": {
                    "parent": {"kind": "finite original JVM", "conclusion": "matched", "observed": "throws IAE"},
                    "fix": {"kind": "finite original JVM", "conclusion": "matched", "observed": obs_fix},
                },
            },
        ],
    }
    review["findings"] = review_findings.findings(review)
    return review


def _make_landing_line(run: str, attempt: str, *, opened: str, closed: str, outcome: str, continues: bool = False, stage_name: str = "merge") -> str:
    row = {
        "schema": "landing-attempt/v1",
        "attempt": attempt,
        "run": run,
        "phase": {"entry": "case-a", "stage": "domain"},
        "opened": opened,
        "closed": closed,
        "outcome": outcome,
        "outsideWriterSeconds": 0.2,
        "overhead": {"outsideWriterSeconds": 0.05},
        "stages": [{"kind": "merge", "name": stage_name, "where": "writer", "state": "measured", "seconds": 0.1}],
        "byKind": {"merge": {"state": "measured", "seconds": 0.1, "stages": {stage_name: 0.1}}},
    }
    if continues:
        row["continues"] = True
    return json.dumps(row, separators=(",", ":"))


def _copy_fixture(intro):
    from viewer_export.coverage_policy import POLICY
    slots = []
    for key, fmt in POLICY["required"].items():
        page, slot = key.split(".", 1)
        value = intro if key == "home.intro" else "Example"
        if key == "home.featured":
            value = json.dumps({**dict.fromkeys(POLICY["featuredFields"], "Example"),
                                "changeId": "pr:github.com/acme/widget#42"})
        if key == "prompts.list":
            value = json.dumps([{"title":"Example", "text":"Example"}])
        slots.append(dict(page=page, slot=slot, text=value, format=fmt))
    return {"copy": slots}


def _setup_fixture_repo(root: Path) -> tuple[commit_writer.Authority, str, Path, Path]:
    """Create a real temporary Git repository with writer authority and complete v2 inputs."""
    repo = root / "repo"
    repo.mkdir()
    _git(repo, "init", "-b", "develop")

    p_sha = "a" * 40
    f_sha = "b" * 40
    pr_url = "https://github.com/acme/widget/pull/42"
    pair_dir = repo / "verification/projects/acme/widget/42" / f"{p_sha}-{f_sha}"

    _write_json(
        pair_dir / "comparison.json",
        {
            "schema": "project-pr-comparison/v1",
            "url": pr_url,
            "kind": "landed",
            "title": "Fix widget parser",
            "before": p_sha,
            "after": f_sha,
            "submittedAt": "2026-12-09T10:00:00Z",
        },
    )
    rev1 = _make_sample_review(pr_url, p_sha, f_sha, obs_fix="returns -1")
    _write_json(pair_dir / "review.json", rev1)
    cand_id = rev1["findings"][0]["id"]
    cand_obs_sha = rev1["findings"][0]["observedSha256"]
    _write_json(
        repo / "verification/review-candidates.json",
        {
            "schema": "review-candidates/v1",
            "decisions": {
                cand_id: {
                    "classification": "regression",
                    "why": "Confirmed behavioral change",
                    "by": "person (session 11111111-1111-1111-1111-111111111111)",
                    "at": "2026-12-09",
                    "observedSha256": cand_obs_sha,
                    "register": {"finding": "VF-065", "entry": 1},
                }
            },
        },
    )
    (repo / "verification/findings.md").write_text(
        f"### VF-065 Upstream register\n\n#### Entries\n\n**1. Widget negative input ({cand_id}).** Confirmed.\n",
        encoding="utf-8",
    )

    # Example (constructed + real-world linked to same PR).
    _write_json(
        repo / "examples/index.json",
        {
            "schema": "examples-index/v2",
            "examples": [
                {
                    "id": "001",
                    "path": "examples/001-demo",
                    "title": "Demo synthetic example",
                    "summary": "Checks bounds.",
                    "origin": "constructed",
                    "system": "Quorum",
                    "verdict": "verified",
                    "verdictLabel": "Verified",
                    "existingTestsPassed": True,
                }
            ],
        },
    )
    _write_json(repo / "examples/001-demo/example.json", {"id": "001", "title": "Demo synthetic example"})
    _write_json(repo / "examples/001-demo/result.json", {"verdict": "verified", "existingTests": {"passed": True}})

    # Two sessions contributing to usage-day bucket 2026-12-09|claude-opus-4-6|high.
    for sid, calls, log_sha in (("sess-a", 10, "1" * 64), ("sess-b", 6, "2" * 64)):
        _write_json(
            repo / f"llm-dlc/traces/{sid}/manifest.json",
            {
                "schema": "llm-trace-manifest/v1",
                "session_id": sid, "redaction_policy": 11,
                "status": "ended",
                "title": f"Session {sid}",
                "client": {"tool": "claude", "version": "1.0"},
                "models": ["claude-opus-4-6"],
                "started": "2026-12-09T10:00:00Z",
                "ended": "2026-12-09T10:30:00Z",
                "commits": [{"commit_id": "deadbeef"}],
                "log": {"sha256": log_sha, "lines": 50, "bytes": 4000, "gzip_bytes": 1000},
                "logs": {
                    log_sha: {
                        "lines": 50,
                        "bytes": 4000,
                        "gzip_bytes": 1000,
                        "url": f"https://terminalvalue.net/raw-traces/{sid}/{log_sha}.jsonl.gz",
                    }
                },
            },
        )
        _write_json(
            repo / f"llm-dlc/traces/{sid}/metrics.json",
            {
                "schema": "llm-trace-metrics/v2", "session_id": sid,
                "source": {"log_sha256": log_sha, "redaction_policy": 11},
                "totals": {
                    "api_calls": calls,
                    "tool_calls": calls * 2,
                    "input_tokens": calls * 100,
                    "output_tokens": calls * 50,
                    "cache_read_tokens": 0,
                    "cache_write_tokens": 0,
                    "commits": 1,
                },
                "by_model": [{"model": "claude-opus-4-6", "api_calls": calls}],
                "by_effort": [{"effort": "high", "api_calls": calls}],
                "by_day": [
                    {
                        "date": "2026-12-09",
                        "api_calls": calls,
                        "tool_calls": calls * 2,
                        "input_tokens": calls * 100,
                        "output_tokens": calls * 50,
                        "cache_read_tokens": 0,
                        "cache_write_tokens": 0,
                    }
                ],
            },
        )

    # Sharded job + result without native execution/fulfillment -> lifecycle.facets sets derived=True!
    jid = "20261209-100000-demo-job"
    _write_json(
        repo / f"verification/jobs/2026/12/09/{jid}.json",
        {
            "id": jid,
            "schema": "itl-job/v2",
            "title": "Verify widget #42",
            "purpose": "proof",
            "capabilities": ["native"],
            "submitted": {"at": "2026-12-09T10:00:00Z", "session": "sess-a", "run": "single-case-a"},
            "steps": [{"name": "verify", "command": "true"}],
        },
    )
    job_path = f"verification/jobs/2026/12/09/{jid}.json"
    spec = json.loads((repo / job_path).read_bytes())
    _write_json(repo / "verification/results/2026/12/09/index.json",
                {"schema":"verification-results-index/v1","results":[{"id":jid,"status":"passed"}]})
    _write_json(
        repo / f"verification/results/2026/12/09/{jid}/result.json",
        {
            "schema": "itl-job-result/v2",
            "job":{"path":job_path, "spec":spec, "sha256":wire.sha256_hex(json.dumps(spec,sort_keys=True).encode())},
            "id": jid,
            "status": "passed",
            "startedAt": "2026-12-09T10:01:00Z",
            "finishedAt": "2026-12-09T10:02:00Z",
            "steps": [
                {"index": 1, "name": "verify", "status": "passed", "exitCode": 0, "expected": True, "wallSeconds": 1.0}
            ],
        },
    )

    # Brief & site copy.
    (repo / "llm-dlc/loops").mkdir(parents=True, exist_ok=True)
    (repo / "llm-dlc/loops/case-a-brief.md").write_text(
        "# Case A Brief\n\n**Proof brief · 9 December 2026**\n\nCheck widget bounds.\n\n## Plan\n\nProve it.\n",
        encoding="utf-8",
    )
    _write_json(
        repo / "llm-dlc/loops/brief-kinds.json",
        {"schema": "brief-kinds/v1", "kinds": {
            "pull-requests": {"for": "PR proofs", "settings": {"model": "claude-opus-4-6"}}}},
    )
    _write_json(
        repo / "llm-dlc/site/copy.json", _copy_fixture("Factory intro"),
    )

    base_sha = _commit(repo, "Initial factory tree\n\nLLM-Trace: sess-a", date="2026-12-09T12:00:00Z")

    # Runtime watcher files (not in git): queue.json & landings.jsonl
    _write_json(
        repo / "llm-dlc/loop-summaries/queue.json",
        {
            "version": 1,
            "defaults": {},
            "entries": [
                {
                    "name": "case-a",
                    "kind": "pull-requests",
                    "state": "done",
                    "done": ["domain-start", "domain-land"],
                    "runs": {"domain": "single-case-a"},
                    "settings": {"model": "claude-opus-4-6"},
                    "added": "2026-12-09T10:00:00Z",
                    "ended": "2026-12-09T11:00:00Z",
                    "copy": "llm-dlc/loops/case-a-brief.md",
                }
            ],
            "families": {"active": "case-a", "since": "2026-12-09T10:00:00Z"},
            "landings": {"n": 1, "at": "2026-12-09T11:00:00Z", "run": "single-case-a"},
            "sessions": {
                "sess-a": {
                    "client": "claude",
                    "parent": None,
                    "worked": [{"entry": "case-a", "phase": "domain", "started": "2026-12-09T10:00:00Z"}],
                }
            },
        },
    )
    landing_file = repo / "llm-dlc/loop-summaries/single-case-a/landings.jsonl"
    landing_file.parent.mkdir(parents=True, exist_ok=True)
    landing_file.write_text(
        _make_landing_line(
            "single-case-a", "att-1", opened="2026-12-09T10:55:00Z", closed="2026-12-09T10:56:00Z", outcome="landed"
        )
        + "\n",
        encoding="utf-8",
    )

    # Initialize commit writer authority cleanly.
    authority = commit_writer.Authority(repo)
    authority.initialize(base_sha, repository="acme/in-the-loop")
    with authority.ledger() as ledger:
        authority.reconcile(ledger)

    traces_state = root / "traces-state"
    originals_home = root / "originals"
    traces_state.mkdir()
    originals_home.mkdir()
    return authority, base_sha, traces_state, originals_home


def _build_seed_from_repo(
    repo: Path,
    authority: commit_writer.Authority,
    base_sha: str,
    seed_dir: Path,
    epoch: str,
    traces_state: Path,
    originals_home: Path,
    *, finding_assessments=False,
) -> Path:
    bundle = read_pinned_bundle(
        SourceInputs(
            repo_root=repo,
            git_sha=base_sha,
            finding_assessments=finding_assessments,
            watcher_root=repo,
            state_root=traces_state,
            originals_home=originals_home,
            ledger_path=authority.directory / "events.sqlite",
        )
    )
    with authority.ledger() as ledger:
        last = ledger.last_event()
    resume = {
        "repository": authority.baseline()["repository"],
        "baseline": authority.ref(commit_writer.BASE),
        "journal": authority.ref(commit_writer.JOURNAL),
        "eventSeq": last["seq"],
        "eventId": last["id"],
    }
    seed_dir.mkdir(parents=True, exist_ok=True)
    ndjson = wire.ndjson_bytes(list(bundle.rows))
    (seed_dir / "rows.ndjson").write_bytes(ndjson)
    desc = {
        "format": wire.SEED_FORMAT,
        "stream": wire.STREAM,
        "schema": wire.SCHEMA,
        "epoch": epoch,
        "source": {"sha": base_sha, "at": "2026-12-09T12:00:00.000Z"},
        "coverage": bundle.coverage,
        "rows": len(bundle.rows),
        "rowsSha256": wire.sha256_hex(ndjson),
        "resume": resume,
    }
    (seed_dir / "seed.json").write_bytes(wire.canonical_bytes(desc))
    return seed_dir


def _attach_receipts(repo):
    path, = (repo / "verification/projects").rglob("review.json")
    parent, fix = [path.parent / "runs" / side / "observations.json" for side in ("p", "f")]
    _write_json(parent, {"value": "throws IAE"})
    _write_json(fix, {"value": "returns -1"})
    doc = json.loads(path.read_text())
    sides = doc["claims"][1]["sides"]
    sides["parent"]["receipt"] = str(parent.relative_to(path.parent))
    sides["fix"]["receipt"] = str(fix.relative_to(repo))
    _write_json(path, doc)
    return doc["findings"][0]["id"], str(parent.relative_to(repo)), str(fix.relative_to(repo))


def _finding(ident, fix, **changes):
    fields = dict(id=ident, public=True, title="The bound is lost", summary="Original returns -1",
                  attack="no: the fixture displays a fixed number without using it as a bound",
                  scope="Original caller", obligation="Retain a valid bound", control="Zero remains zero",
                  date="2026-12-14", lastTested="2026-12-09", review="reviewed", interpretation="breach",
                  surface="public-api", impact="demonstrated", origin="introduced", upstream="unchecked",
                  action="hold", issues=[], fixes=[], checks=[
                      {"target": "merge", "result": "reproduced", "detail": "Negative bound",
                       "evidence": fix}],
                  assessor="reviewer", subject="demo", prediction="negative", basis="contract",
                  reach="public caller", limits="private notes about limits", search="unchecked",
                  rationale="private notes about next steps", revisit="new release")
    return dict(fields, **changes)


def _record_finding(repo, proposal):
    import finding_decisions
    import review_candidates

    _, made = finding_decisions.prepare(repo, [proposal], actor="test")
    (repo / review_candidates.DECISIONS).write_text(review_candidates.encoded(repo, made))


class LiveSocket(unittest.TestCase):
    def test_a_long_temporary_folder_leaves_the_socket_in_reach(self) -> None:
        # 2026-12-24: with a TMPDIR of its own, one session's path to the socket had 109 characters. Linux allows 107.
        with tempfile.TemporaryDirectory() as td:
            long = Path(td, "a" * 60, "b" * 60)
            long.mkdir(parents=True)
            with patch.object(tempfile, "tempdir", str(long)), _socket_folder() as (root, sock_path):
                self.assertGreater(len(str(root / "live.sock")), 107)
                receiver = LiveDgramReceiver(sock_path)
                receiver.open()
                try:
                    self.assertTrue((root / "live.sock").is_socket())
                    self.assertTrue(live.send_live_event_nonblocking({"kind": "tool", "tool": "Read"}, socket_path=str(sock_path)))
                    self.assertEqual([event["kind"] for event in receiver.drain()], ["tool"])
                finally:
                    receiver.close()


class TestContinuousFactoryIntegration(unittest.TestCase):
    @cost("tool")
    def test_assessments_use_pinned_inputs_match_a_clean_seed_and_respect_withdrawal(self):
        from viewer_snapshot import snapshot_evidence
        from viewer_snapshot.snapshot_inventory import Audit

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            authority, initial, state, originals = _setup_fixture_repo(root)
            repo = authority.root
            epoch = new_epoch()
            seed = _build_seed_from_repo(repo, authority, initial, root / "seed", epoch, state, originals)
            ob = Outbox(root / "outbox", epoch, repo_root=repo)
            ident, parent, fix = _attach_receipts(repo)
            control = "verification/experiments/demo/control.json"
            _write_json(repo / control, {"value": "valid"})
            decision = _finding(ident, fix, inputs=[control])
            _record_finding(repo, decision)

            with RecordsStore(root / "data", "dev", epoch, repo_root=repo) as rs:
                engine = RecordsEngine(repo_root=repo, records_store=rs, outbox=ob, watcher_root=repo,
                                       traces_state_root=state, originals_home=originals)
                engine.init_from_seed(seed)

                def checkpoint(name):
                    before = rs.source_pin()["sha"]
                    after = _commit(repo, name)
                    _admit_commit(authority, before, after, name)
                    _emit_checkpoint(authority, before, after)
                    engine.run_once()
                    return after

                def projected():
                    git = readers.GitPinned(repo, rs.source_pin()["sha"])
                    audit = Audit()
                    snapshot_evidence.collect(git, audit, finding_assessments=engine.finding_assessments)
                    rows = [r.data for r in rs.list_records("issue")]
                    self.assertEqual(rows, [r["data"] for (kind, _), r in audit.rows.items() if kind == "issue"])
                    return rows, audit

                pin = checkpoint("decision")
                rich = _build_seed_from_repo(repo, authority, pin, root / "rich", epoch, state, originals,
                                             finding_assessments=True)
                with self.assertRaisesRegex(wire.SeedError, "finding-assessments"):
                    engine.init_from_seed(rich, dry_run=True)
                rows, _ = projected()
                self.assertNotIn("assessment", rows[0])
                self.assertNotEqual(rows[0]["publicStatus"], "registered")
                engine.finding_assessments = True
                self.assertEqual(engine.run_once().status, "emitted")
                rows, audit = projected()
                self.assertEqual(audit.details["findings"]["confirmed"], [ident])
                self.assertEqual(rows[0]["assessment"]["receipts"],
                                 dict(parent=parent, fix=fix))
                self.assertNotIn("private notes", json.dumps(rows))
                self.assertTrue(any(audit.inputs[k]["locator"] == control for k in audit.provenance["issue"][ident]))
                self.assertEqual(engine.run_once().status, "noop")

                # Changing only the upstream record must not require another proof.
                later = dict(decision, date="2026-12-15", upstream="tracked", action="link-only",
                             issues=["https://example.org/issues/7"])
                _record_finding(repo, later)
                checkpoint("report-only")
                rows, _ = projected()
                self.assertEqual(rows[0]["assessment"]["issues"], later["issues"])
                self.assertEqual(len(rows[0]["assessment"]["history"]), 2)

                # A newer claim may not reuse permission to display text or
                # values from the previously assessed version of the claim.
                review, = (repo / "verification/projects").rglob("review.json")
                original = review.read_bytes()
                revised = json.loads(original)
                claim = revised["claims"][1]
                claim["statement"] = "unreviewed replacement"
                claim["expected"] = {"fix": "unreviewed prediction"}
                claim["sides"]["fix"]["observation"] = "unreviewed result"
                _write_json(review, revised)
                checkpoint("replacement")
                rows, _ = projected()
                self.assertNotIn("unreviewed", json.dumps(rows))
                self.assertIsNotNone(rows[0]["pr"])
                self.assertFalse(any(rows[0]["links"].values()))
                self.assertFalse(any(rows[0]["assessment"]["receipts"].values()))
                self.assertEqual(rows[0]["assessment"]["review"], "needs-review")
                self.assertTrue(rows[0]["assessment"]["history"])
                review.write_bytes(original)
                _write_json(repo / control, {"value": "changed"})
                checkpoint("external-control")
                rows, audit = projected()
                self.assertEqual(rows[0]["assessment"]["review"], "needs-review")
                self.assertEqual(audit.details["findings"]["confirmed"], [])
                _write_json(repo / control, {"value": "valid"})
                checkpoint("restore-control")
                self.assertEqual(projected()[0][0]["assessment"]["status"], "external")

                engine.finding_assessments = False
                engine.run_once()
                self.assertNotIn("assessment", projected()[0][0])
                engine.finding_assessments = True
                engine.run_once()
                withdrawn = dict(later, public=False, withdrawn=True)
                _record_finding(repo, withdrawn)
                checkpoint("withdraw")
                rows, audit = projected()
                self.assertEqual(rows, [])
                self.assertEqual(audit.details["findings"]["suppressed"], 1)
                self.assertEqual(audit.details["findings"]["lostCandidates"], [])

    @cost("tool")
    def test_a_finding_links_only_explicit_verified_sessions_and_loses_the_link_at_a_fence(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            authority, initial, state, originals = _setup_fixture_repo(root)
            repo = authority.root
            epoch = new_epoch()
            seed = _build_seed_from_repo(repo, authority, initial, root / "seed", epoch, state, originals)
            sid = "11111111-1111-1111-1111-111111111111"
            digest = "1" * 64
            for file in ("manifest.json", "metrics.json"):
                old = repo / "llm-dlc/traces/sess-a" / file
                _write_json(old.parent.parent / sid / file, dict(json.loads(old.read_text()), session_id=sid))
            ident, _, fix = _attach_receipts(repo)
            decision = _finding(ident, fix, discoverySession=sid)
            _record_finding(repo, decision)
            after = _commit(repo, "discovery")
            _admit_commit(authority, initial, after, "discovery")
            _emit_checkpoint(authority, initial, after)

            with RecordsStore(root / "data", "dev", epoch, repo_root=repo) as rs:
                engine = RecordsEngine(repo_root=repo, records_store=rs, outbox=Outbox(root / "out", epoch, repo_root=repo),
                                       watcher_root=repo, traces_state_root=state, originals_home=originals,
                                       finding_assessments=True)
                engine.init_from_seed(seed)

                def tick():
                    result = engine.run_once()
                    self.assertEqual(result.source_pin_sha, after)
                    issue = rs.get_record("issue", ident).data
                    self.assertIsNone(issue["classifiedBySession"])
                    self.assertNotIn("confirmationSession", issue["assessment"])
                    return issue["assessment"].get("discoverySession")

                self.assertIsNone(tick())
                facts = state / "facts/publications.jsonl"
                facts.parent.mkdir()
                facts.write_text(json.dumps(dict(schema="itl-publication/v1", session=sid,
                                 digest="sha256:" + digest, disposition="public", url="https://example.org/trace")) + "\n")
                self.assertEqual(tick(), sid)
                marker = readers.trace_destination(sid, digest) + ".withdrawn"
                _write_json(originals / "publication-fences" / marker, {"disposition": "withdrawn"})
                self.assertIsNone(tick())

    @cost("tool")
    def test_checkpoint_gating_multi_commit_data_dependencies_and_clean_parity(self) -> None:
        """
        End-to-end integration test covering:
        - Read-only ledger access (zero mutations to events.sqlite)
        - Local CommitLanded alone does NOT advance public proof totals
        - Multi-commit DevelopCheckpointPublished covers subsumed requests and counts commits once
        - Reassessment preserves change identity and rebuilds whole change
        - Stale review candidate classification marked publicStatus='stale'
        - Usage-day attribution change updates BOTH former and new buckets
        - Withdrawal fence takes effect BEFORE final TraceWithdrawn event with NO Git change
        - Missing queue.json marks unavailable without deleting rows
        - Truncated append + continuation folding + rotation on landings.jsonl
        - Preserves seeded row outside incremental authority
        - Incremental final state matches clean build from the same captured inputs!
        """
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            authority, base_sha, traces_state, originals_home = _setup_fixture_repo(root)
            repo = authority.root
            epoch = new_epoch()

            seed_dir = _build_seed_from_repo(
                repo, authority, base_sha, root / "seed", epoch, traces_state, originals_home
            )
            ob = Outbox(root / "outbox", epoch, repo_root=repo)
            state_root = root / "export-state"

            with RecordsStore(state_root, "dev", epoch, repo_root=repo) as rs:
                eng = RecordsEngine(
                    repo_root=repo,
                    outbox=ob,
                    records_store=rs,
                    watcher_root=repo,
                    traces_state_root=traces_state,
                    originals_home=originals_home,
                )
                init_res = eng.init_from_seed(seed_dir, destinations=["dev-r2"])
                self.assertEqual(init_res["status"], "adopted")

                # Verify derived job facets from jobs/lifecycle.py!
                jrec = rs.get_record("job", "20261209-100000-demo-job")
                self.assertIsNotNone(jrec)
                self.assertEqual(jrec.data["executionStatus"], "passed")
                self.assertEqual(jrec.data["fulfillmentStatus"], "fulfilled")
                self.assertTrue(jrec.data["derived"])

                # Verify initial issue is registered & current.
                iss_list = rs.list_records("issue")
                self.assertEqual(len(iss_list), 1)
                self.assertEqual(iss_list[0].data["publicStatus"], "registered")
                self.assertTrue(iss_list[0].data["current"])

                # Confirm exporter inserted ZERO deliveries into commit_writer's events.sqlite.
                with authority.ledger() as ledger:
                    exporter_deliveries = [
                        d for d in ledger.status() if d["consumer"] not in commit_writer.EFFECTS
                    ]
                    self.assertEqual(exporter_deliveries, [])

                # 1. Land commit 1 (reassessment + changed candidate observation making decision stale)
                #    and commit 2 (session sess-b attribution changes from high -> medium).
                p_sha, f_sha = "a" * 40, "b" * 40
                pr_url = "https://github.com/acme/widget/pull/42"
                reassess_dir = repo / "verification/projects/acme/widget/42" / f"{p_sha}-{f_sha}" / "assessments/recheck-v2"
                _write_json(
                    reassess_dir / "comparison.json",
                    {
                        "schema": "project-pr-comparison/v1",
                        "url": pr_url,
                        "kind": "landed",
                        "title": "Fix widget parser",
                        "before": p_sha,
                        "after": f_sha,
                        "submittedAt": "2026-12-10T08:00:00Z",
                    },
                )
                rev2 = _make_sample_review(pr_url, p_sha, f_sha, obs_fix="returns -2 (changed obs)")
                _write_json(reassess_dir / "review.json", rev2)
                c1_sha = _commit(repo, "Add reassessment review\n\nLLM-Trace: sess-b", date="2026-12-10T08:00:00Z")
                _admit_commit(authority, base_sha, c1_sha, "sub-1")

                # Without DevelopCheckpointPublished, running once MUST NOT advance public change or commit-day!
                r_unpub = eng.run_once(now="2026-12-10T08:05:00.000Z")
                self.assertEqual(r_unpub.source_pin_sha, base_sha)
                self.assertEqual(len(rs.get_record("change", "pr:github.com/acme/widget#42").data["reviews"]), 1)
                self.assertIsNone(rs.get_record("commit-day", "2026-12-10"))

                # Commit 2: shift sess-b effort from high -> medium.
                _write_json(
                    repo / "llm-dlc/traces/sess-b/metrics.json",
                    {
                        "schema": "llm-trace-metrics/v2", "session_id": "sess-b",
                        "source": {"log_sha256": "2"*64, "redaction_policy": 11},
                        "totals": {
                            "api_calls": 6,
                            "tool_calls": 12,
                            "input_tokens": 600,
                            "output_tokens": 300,
                            "cache_read_tokens": 0,
                            "cache_write_tokens": 0,
                            "commits": 1,
                        },
                        "by_model": [{"model": "claude-opus-4-6", "api_calls": 6}],
                        "by_effort": [{"effort": "medium", "api_calls": 6}],
                        "by_day": [
                            {
                                "date": "2026-12-09",
                                "api_calls": 6,
                                "tool_calls": 12,
                                "input_tokens": 600,
                                "output_tokens": 300,
                                "cache_read_tokens": 0,
                                "cache_write_tokens": 0,
                            }
                        ],
                    },
                )
                c2_sha = _commit(repo, "Update sess-b effort attribution", date="2026-12-10T09:00:00Z")
                _admit_commit(authority, c1_sha, c2_sha, "sub-2")

                # Confirm ONE DevelopCheckpointPublished covering BOTH c1_sha and c2_sha (subsuming c1)!
                _emit_checkpoint(authority, base_sha, c2_sha)
                # Cutting the cycle after the attribution move must leave the old buckets recoverable.
                with patch.object(rs, "apply_changes", side_effect=RuntimeError("before batch")):
                    with self.assertRaisesRegex(RuntimeError, "before batch"):
                        eng.run_once()
                self.assertEqual(rs.source_pin()["sha"], base_sha)
                rs.close()
                rs.open()
                r_chk = eng.run_once(now="2026-12-10T09:05:00.000Z")
                self.assertEqual(r_chk.status, "emitted")
                self.assertEqual(r_chk.source_pin_sha, c2_sha)

                # Reassessment kept same change identity and rebuilt BOTH reviews!
                ch = rs.get_record("change", "pr:github.com/acme/widget#42")
                self.assertEqual(len(ch.data["reviews"]), 2)
                # Commit-day counted both commits on 2026-12-10 once (1 traced, 1 untraced).
                cd10 = rs.get_record("commit-day", "2026-12-10")
                self.assertEqual(cd10.data, {"date": "2026-12-10", "commits": 2, "traced": 1})
                # Issue observation changed -> previously confirmed decision is now publicStatus='stale'!
                iss_after = rs.list_records("issue")[0]
                self.assertEqual(iss_after.data["publicStatus"], "stale")
                # Usage-day updated BOTH former 'high' bucket (now 10 calls from sess-a alone) AND new 'medium' bucket (6 calls)!
                u_high = rs.get_record("usage-day", "2026-12-09|claude-opus-4-6|high")
                u_med = rs.get_record("usage-day", "2026-12-09|claude-opus-4-6|medium")
                self.assertEqual(u_high.data["apiCalls"], 10)
                self.assertEqual(u_med.data["apiCalls"], 6)

                # 2. Withdrawal fence BEFORE any TraceWithdrawn event and with NO Git change!
                fence_dir = originals_home / "publication-fences"
                fence_dir.mkdir(parents=True, exist_ok=True)
                dest_a = readers.trace_destination("sess-a", "1" * 64)
                _write_json(
                    fence_dir / f"{dest_a}.withdrawn",
                    {"session": "sess-a", "sha256": "1" * 64, "disposition": "withdrawn", "readback": "pending"},
                )
                r_fence = eng.run_once(now="2026-12-10T09:10:00.000Z")
                self.assertEqual(r_fence.status, "emitted")
                sess_a = rs.get_record("session", "sess-a")
                self.assertEqual(sess_a.data["archiveState"], "withheld")
                self.assertIsNone(sess_a.data["publicUrl"])

                # An execution starts while the checkpoint, journal, and queue stay put.
                watch = repo / "llm-dlc/loop-summaries/single-single-case-a/watch.json"
                _write_json(watch, {"legs": [{"started": "2026-12-10T09:10:30Z", "model": "astra"}]})
                turn = eng.run_once(now="2026-12-10T09:11:00.000Z")
                self.assertEqual(turn.status, "emitted")
                case = rs.get_record("case", "case-a")
                self.assertEqual(case.data["lifecycle"]["executions"][0]["model"], "astra")
                self.assertEqual(turn.work["briefScans"], 0)

                # 3. Missing queue.json -> marks unavailable, emits NO deletions, keeps valid data!
                q_path = repo / "llm-dlc/loop-summaries/queue.json"
                q_backup = q_path.read_text("utf-8")
                q_path.unlink()
                eng.run_once(now="2026-12-10T09:12:00.000Z")
                self.assertEqual(rs.coverage()["queue"], "unavailable")
                self.assertIsNotNone(rs.get_record("queue", "queue"))
                self.assertIsNotNone(rs.get_record("case", "case-a"))
                pending = json.loads(q_backup)
                pending["entries"][0]["intake"] = {"pending": True}
                for damaged in ("{}", '{"entries":[{}]}', json.dumps(pending)):
                    q_path.write_text(damaged)
                    eng.run_once()
                    self.assertEqual(rs.coverage()["case"], "unavailable")
                    self.assertIsNotNone(rs.get_record("case", "case-a"))
                # Restore queue.json for subsequent parity check.
                q_path.write_text(q_backup, encoding="utf-8")

                # 4. Truncated append + continuation folding on landings.jsonl!
                landing_file = repo / "llm-dlc/loop-summaries/single-case-a/landings.jsonl"
                cont_line = _make_landing_line(
                    "single-case-a",
                    "att-1",
                    opened="2026-12-09T10:55:00Z",
                    closed="2026-12-09T10:59:00Z",
                    outcome="landed",
                    continues=True,
                    stage_name="checkpoint",
                )
                # Append incomplete half-line first (no trailing LF).
                with landing_file.open("ab") as fh:
                    fh.write(cont_line[:30].encode("utf-8"))
                eng.run_once(now="2026-12-10T09:13:00.000Z")
                self.assertEqual(rs.get_record("landing", "single-case-a#att-1").data["closed"], "2026-12-09T10:56:00Z")
                # Finish the trailing line + LF -> folds continuation!
                with landing_file.open("ab") as fh:
                    fh.write((cont_line[30:] + "\n").encode("utf-8"))
                with patch.object(rs, "apply_changes", side_effect=RuntimeError("after offset")):
                    with self.assertRaisesRegex(RuntimeError, "after offset"):
                        eng.run_once()
                rs.close()
                rs.open()
                r_land = eng.run_once(now="2026-12-10T09:14:00.000Z")
                self.assertEqual(r_land.status, "emitted")
                self.assertEqual(rs.get_record("landing", "single-case-a#att-1").data["closed"], "2026-12-09T10:59:00Z")

                # 4b. Rotation/truncation of landings.jsonl (replaced with a new inode containing att-2).
                rotated = landing_file.with_suffix(".jsonl.new")
                rotated.write_text(
                    _make_landing_line(
                        "single-case-a",
                        "att-1",
                        opened="2026-12-09T10:55:00Z",
                        closed="2026-12-09T10:59:00Z",
                        outcome="landed",
                    )
                    + "\n"
                    + _make_landing_line(
                        "single-case-a",
                        "att-2",
                        opened="2026-12-10T09:00:00Z",
                        closed="2026-12-10T09:01:00Z",
                        outcome="landed",
                    )
                    + "\n",
                    encoding="utf-8",
                )
                os.replace(rotated, landing_file)
                r_rot = eng.run_once(now="2026-12-10T09:15:00.000Z")
                self.assertEqual(r_rot.status, "emitted")
                self.assertIsNotNone(rs.get_record("landing", "single-case-a#att-2"))

                # 4c. Late ViewPublished (projection/metrics) with no new Git checkpoint is processed cleanly.
                repo_id = authority.baseline()["repository"]
                with authority.ledger() as ledger:
                    ledger.fact(
                        repo_id,
                        "ViewPublished",
                        "projection/metrics",
                        commit_writer.key(["late-metrics", c2_sha]),
                        {"revision": c2_sha, "input": c2_sha, "requested": c2_sha, "handler": "metrics", "files": {}},
                    )
                r_late = eng.run_once(now="2026-12-10T09:16:00.000Z")
                self.assertIn(r_late.status, ("noop", "emitted"))

                # 5. Compare incremental state to a CLEAN build from the same captured inputs!
                clean = read_pinned_bundle(
                    SourceInputs(
                        repo_root=repo,
                        git_sha=c2_sha,
                        watcher_root=repo,
                        state_root=traces_state,
                        originals_home=originals_home,
                        ledger_path=authority.directory / "events.sqlite",
                    )
                )
                clean_map = {(r["type"], r["key"]): wire.logical_hash(r["data"]) for r in clean.rows}
                inc_map = {(r.type, r.key): r.logical_hash for r in rs.list_records()}
                self.assertEqual(inc_map, clean_map)

                # Verify outbox passes full check!
                audit = ob.verify_lane("records", lane_store=rs)
                self.assertTrue(audit["ok"], f"outbox audit failed: {audit['problems']}")

    @cost("tool")
    def test_restored_ledger_pauses_until_reanchored(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            authority, base_sha, traces_state, originals_home = _setup_fixture_repo(root)
            repo = authority.root
            epoch = new_epoch()
            seed_dir = _build_seed_from_repo(
                repo, authority, base_sha, root / "seed", epoch, traces_state, originals_home
            )
            ob = Outbox(root / "outbox", epoch, repo_root=repo)
            state_root = root / "export-state"

            with RecordsStore(state_root, "dev", epoch, repo_root=repo) as rs:
                eng = RecordsEngine(
                    repo_root=repo,
                    outbox=ob,
                    records_store=rs,
                    watcher_root=repo,
                    traces_state_root=traces_state,
                    originals_home=originals_home,
                )
                eng.init_from_seed(seed_dir)

                # Simulate restored/rewritten ledger with a different event ID at stored cursor seq.
                import sqlite3

                conn = sqlite3.connect(authority.directory / "events.sqlite")
                try:
                    conn.execute("UPDATE events SET id=? WHERE seq=1", ("f" * 64,))
                    conn.commit()
                finally:
                    conn.close()

                res = eng.run_once(now="2026-12-10T10:00:00.000Z")
                self.assertEqual(res.status, "paused")
                self.assertIn("mismatch", res.paused_reason or "")
                self.assertIsNotNone(rs.paused_reason())
                # A newer public checkpoint must not disappear behind the restored ledger cursor.
                nxt = _commit(repo, "Confirmed after recovery")
                _admit_commit(authority, base_sha, nxt, "after-restore")
                _emit_checkpoint(authority, base_sha, nxt)
                saved = rs.ledger_cursor()
                with patch.object(rs, "apply_changes", side_effect=RuntimeError("rebuild failed")):
                    with self.assertRaisesRegex(RuntimeError, "rebuild failed"):
                        eng.run_once(reanchor=True)
                self.assertEqual(rs.ledger_cursor(), saved)
                self.assertIsNotNone(rs.paused_reason())
                eng.run_once(reanchor=True)
                self.assertEqual(rs.source_pin()["sha"], nxt)
                self.assertIsNone(rs.paused_reason())
                self.assertEqual(eng.run_once().status, "noop")
                # A persistent unrelated fence cannot turn an idle poll into a history scan.
                fence = originals_home / "publication-fences" / ("0" * 64 + ".withdrawn")
                fence.parent.mkdir(exist_ok=True)
                fence.write_text("{}")
                with patch.object(readers.GitPinned, "read_many", side_effect=AssertionError("read on idle")):
                    for _ in range(2):
                        cycle = eng.run_once()
                        self.assertEqual(cycle.status, "noop")
                        self.assertEqual(cycle.work["sessionRowsRead"], 0)

    @cost("tool")
    def test_preserves_seeded_rows_when_legacy_source_absent_and_pre_admission_clean(self) -> None:
        """
        Verify:
        - A missing legacy/unavailable source does not silently delete a seeded row.
        - Read-only exporter scans leave a pre-admission writer ledger with zero added deliveries/commands.
        """
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            authority, base_sha, traces_state, originals_home = _setup_fixture_repo(root)
            repo = authority.root
            epoch = new_epoch()

            # Build seed containing a legacy site-copy row plus an extra legacy example row.
            seed_dir = _build_seed_from_repo(
                repo, authority, base_sha, root / "seed", epoch, traces_state, originals_home
            )
            # Remove llm-dlc/site/copy.json in a checkpointed commit -> site-copy becomes unavailable.
            (repo / "llm-dlc/site/copy.json").unlink()
            c1 = _commit(repo, "Remove site copy file", date="2026-12-10T10:00:00Z")
            _admit_commit(authority, base_sha, c1, "sub-rm-site")
            _emit_checkpoint(authority, base_sha, c1)

            ob = Outbox(root / "outbox", epoch, repo_root=repo)
            state_root = root / "export-state"
            with RecordsStore(state_root, "dev", epoch, repo_root=repo) as rs:
                eng = RecordsEngine(
                    repo_root=repo,
                    outbox=ob,
                    records_store=rs,
                    watcher_root=repo,
                    traces_state_root=traces_state,
                    originals_home=originals_home,
                )
                eng.init_from_seed(seed_dir)
                self.assertIsNotNone(rs.get_record("site-copy", "home.intro"))

                eng.run_once(now="2026-12-10T10:05:00.000Z")
                # Seeded site-copy rows MUST be preserved when llm-dlc/site/copy.json is missing!
                self.assertIsNotNone(rs.get_record("site-copy", "home.intro"))
                self.assertIsNotNone(rs.get_record("site-copy", "about.body"))
                self.assertTrue(ob.verify_lane("records", lane_store=rs)["ok"])

            # Verify a fresh pre-admission paused authority has zero deliveries/commands after read_authority_snapshot.
            root2 = Path(td) / "pre-admit"
            root2.mkdir()
            auth2, _sha2, _ts2, _oh2 = _setup_fixture_repo(root2)
            auth2.set_mode("paused")
            snap = readers.ledger_reader.read_authority_snapshot(auth2.root)
            self.assertEqual(snap.mode, "paused")
            with auth2.ledger() as ledger:
                self.assertEqual(ledger.status(), [])
                self.assertEqual(ledger.db.execute("SELECT COUNT(*) FROM commands").fetchone()[0], 0)

    @cost("tool")
    def test_duplicate_reordered_triggers_bounded_scan_and_expired_reader_takeover(self) -> None:
        """
        Verify duplicate/reordered ledger triggers, small bounded scan_limit pagination,
        and stale/expired reader takeover produce zero duplicate events and exact final state.
        """
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            authority, base_sha, traces_state, originals_home = _setup_fixture_repo(root)
            repo = authority.root
            epoch = new_epoch()
            seed_dir = _build_seed_from_repo(
                repo, authority, base_sha, root / "seed", epoch, traces_state, originals_home
            )
            ob = Outbox(root / "outbox", epoch, repo_root=repo)
            state_root = root / "export-state"

            # Emit 6 commits + duplicate/reordered ViewPublished + TracePublished triggers + final covering checkpoint.
            cur = base_sha
            repo_id = authority.baseline()["repository"]
            for i in range(4):
                _write_json(
                    repo / "llm-dlc/site/copy.json", _copy_fixture(f"Factory intro v{i + 1}"),
                )
                nxt = _commit(repo, f"Update site copy v{i + 1}", date=f"2026-12-10T12:0{i}:00Z")
                _admit_commit(authority, cur, nxt, f"sub-dup-{i}")
                # Emit duplicate & out-of-order ViewPublished / TracePublished facts referencing earlier commits.
                with authority.ledger() as ledger:
                    ledger.fact(
                        repo_id,
                        "ViewPublished",
                        "projection/metrics",
                        commit_writer.key(["reordered", i, base_sha]),
                        {"revision": base_sha, "input": base_sha, "requested": base_sha, "handler": "metrics", "files": {}},
                    )
                    ledger.fact(
                        repo_id,
                        "TracePublished",
                        readers.trace_destination("sess-a", "1" * 64),
                        commit_writer.key(["dup-trace", i]),
                        {"session": "sess-a", "sha256": "1" * 64, "url": f"https://terminalvalue.net/raw-traces/sess-a/{'1'*64}.jsonl.gz"},
                    )
                cur = nxt
            _emit_checkpoint(authority, base_sha, cur)

            # Initialize and drain ledger with tiny bounded scan_limit=2 across multiple restarts (expired reader takeover).
            with RecordsStore(state_root, "dev", epoch, repo_root=repo) as rs:
                eng = RecordsEngine(
                    repo_root=repo,
                    outbox=ob,
                    records_store=rs,
                    watcher_root=repo,
                    traces_state_root=traces_state,
                    originals_home=originals_home,
                )
                eng.init_from_seed(seed_dir)

            emitted_batches = 0
            for step in range(20):
                # Re-open store each tick to exercise restart / expired-reader handover!
                with RecordsStore(state_root, "dev", epoch, repo_root=repo) as rs:
                    eng = RecordsEngine(
                        repo_root=repo,
                        outbox=ob,
                        records_store=rs,
                        watcher_root=repo,
                        traces_state_root=traces_state,
                        originals_home=originals_home,
                    )
                    r = eng.run_once(scan_limit=2, now=f"2026-12-10T12:20:{step:02d}.000Z")
                    if r.status == "emitted":
                        emitted_batches += 1
                    if r.scanned_events == 0 and r.source_pin_sha == cur:
                        break

            with RecordsStore(state_root, "dev", epoch, readonly=True, repo_root=repo) as rs:
                self.assertEqual(rs.source_pin()["sha"], cur)
                self.assertEqual(rs.get_record("site-copy", "home.intro").data["text"], "Factory intro v4")
                # Only 1 emitted change batch (at the covering checkpoint), ZERO duplicate events on subsequent ticks!
                self.assertEqual(emitted_batches, 1)
                self.assertEqual(rs.get_record("commit-day", "2026-12-10").data["commits"], 4)
                self.assertTrue(ob.verify_lane("records", lane_store=rs)["ok"])

    @cost("tool")
    def test_live_shared_session_legs_early_end_and_nonblocking_loop_hook(self) -> None:
        """
        Verify:
        - Two concurrent legs reusing the SAME session ID get independent streamIds and display positions.
        - A leg ending before its first trace manifest exists is handled cleanly.
        - loop-common.sh's show_progress mirrors normalized events nonblockingly (Unix SOCK_DGRAM & spool),
          strips commands/thinking/secrets, and never stalls when socket is missing or spool is full.
        """
        with _socket_folder() as (root, sock_path):
            authority, base_sha, _ts, _oh = _setup_fixture_repo(root)
            repo = authority.root
            epoch = new_epoch()
            ob = Outbox(root / "outbox", epoch, repo_root=repo)
            state_root = root / "export-state"

            # Emit two concurrent legs reusing session 'shared-sess' + one early-ending leg with no manifest.
            repo_id = authority.baseline()["repository"]
            with authority.ledger() as ledger:
                for leg_num, run_name, entry_name, phase in (
                    (1, "run-alpha", "entry-alpha", "setup"),
                    (2, "run-beta", "entry-beta", "domain"),
                    (3, "run-gamma", "entry-gamma", "domain"),
                ):
                    cmd_id = commit_writer.key(["cont", run_name, leg_num])
                    ledger.issue(
                        repo_id,
                        cmd_id,
                        "ContinueRun",
                        f"run/{run_name}",
                        {"run": run_name, "leg": str(leg_num), "entry": entry_name, "phase": phase},
                        [],
                    )
                    ledger.fact(
                        repo_id,
                        "AgentLegStarted",
                        f"run/{run_name}",
                        cmd_id,
                        {"run": run_name, "leg": str(leg_num), "pid": 1000 + leg_num, "reservation": cmd_id},
                    )
                    if leg_num == 3:
                        # Leg 3 ends immediately before any trace manifest exists!
                        ledger.fact(
                            repo_id,
                            "AgentLegEnded",
                            f"run/{run_name}",
                            cmd_id,
                            {"run": run_name, "leg": str(leg_num), "outcome": "clean", "status": 0},
                        )

            receiver = LiveDgramReceiver(sock_path)
            receiver.open()
            try:
                with LiveStore(state_root, "dev", epoch, repo_root=repo) as ls:
                    pub = LivePublisher(
                        repo_root=repo,
                        outbox=ob,
                        live_store=ls,
                        watcher_root=repo,
                        dgram_receiver=receiver,
                        spool_file=root / "fallback",
                        max_spool_bytes=16384,
                    )
                    res1 = pub.run_once(now="2026-12-10T10:00:00.000Z")
                    self.assertEqual(res1.status, "emitted")
                    # Two active legs (alpha, beta); gamma already ended cleanly.
                    active = ls.active_legs()
                    self.assertEqual(len(active), 2)
                    self.assertEqual(len({leg["stream_id"] for leg in active}), 2)
                    cause_alpha = commit_writer.key(["cont", "run-alpha", 1])
                    cause_beta = commit_writer.key(["cont", "run-beta", 2])
                    cause_gamma = commit_writer.key(["cont", "run-gamma", 3])
                    self.assertEqual(ls.get_leg_by_cause(cause_gamma)["status"], "clean")

                    # Run real loop-common.sh show_progress piping stream-json for BOTH legs sharing 'shared-sess'.
                    secret_cmd = "curl -H 'Authorization: Bearer " + ("Tok9" * 8) + "' https://example.invalid"
                    stream_lines = "\n".join(
                        [
                            json.dumps(
                                {
                                    "type": "assistant",
                                    "message": {
                                        "content": [
                                            {"type": "thinking", "thinking": "private chain of thought"},
                                            {"type": "tool_use", "name": "Bash", "input": {"command": secret_cmd}},
                                            {"type": "text", "text": "Finished analyzing."},
                                        ]
                                    },
                                }
                            ),
                            json.dumps({"type": "system", "subtype": "compact_boundary"}),
                        ]
                    ) + "\n"

                    for cause_id, run_name in ((cause_alpha, "run-alpha"), (cause_beta, "run-beta")):
                        env = {
                            **os.environ,
                            "LOOP_TURN_SESSION": "shared-sess",
                            "LOOP_TURN_CLIENT": "claude",
                            "LOOP_TURN_KIND": "turn",
                            "ITL_VIEWER_LIVE_SOCKET": str(sock_path),
                            "ITL_VIEWER_LIVE_SPOOL": str(root / "fallback"),
                            **({"ITL_VIEWER_LIVE_CAUSE": cause_id} if run_name == "run-alpha" else {}),
                            "ITL_VIEWER_LIVE_RUN": run_name,
                        }
                        proc = subprocess.run(
                            ["bash", "-c", f"source '{TOOLS_DIR / 'loop-common.sh'}' && show_progress"],
                            input=stream_lines,
                            text=True,
                            capture_output=True,
                            check=True,
                            env=env,
                            cwd=root,
                        )
                        self.assertEqual(proc.returncode, 0)

                    res2 = pub.run_once(now="2026-12-10T10:00:02.000Z")
                    self.assertEqual(res2.status, "emitted")
                    self.assertFalse((root / "fallback").exists())
                    self.assertEqual(len(ls.active_legs()), 2)
                    self.assertEqual(res2.ingested_events, 6)  # 3 events per leg (thinking dropped!)

                    # Verify independent display positions (1..3 per leg), arg=None, no secrets/thinking!
                    b2 = ls.get_batch(res2.batch_id, load_segments=True)
                    log_segs = [s for s in b2.segments if s.type == "log-event"]
                    events_by_stream: dict[str, list[dict]] = {}
                    for seg in log_segs:
                        for line in seg.content.decode("utf-8").splitlines():
                            env_obj = json.loads(line)
                            d = env_obj["data"]
                            self.assertIsNone(d["arg"])
                            self.assertNotIn("private chain", d["text"])
                            self.assertNotIn("Tok9", json.dumps(env_obj))
                            events_by_stream.setdefault(d["streamId"], []).append(d)
                    self.assertEqual(len(events_by_stream), 2)
                    for sid, evs in events_by_stream.items():
                        self.assertEqual([e["seq"] for e in evs], [1, 2, 3])
                        self.assertEqual([e["kind"] for e in evs], ["tool", "reply", "compaction"])
                        self.assertEqual(evs[0]["tool"], "shell")
                        # Default text mode keeps free-form reply text disabled!
                        self.assertEqual(evs[1]["text"], "Completed reply")

                    # Verify full-spool bounded drop preserves display positions and exposes gap count!
                    small_pub = LivePublisher(
                        repo_root=repo,
                        outbox=ob,
                        live_store=ls,
                        watcher_root=repo,
                        max_spool_bytes=450,
                    )
                    for _ in range(5):
                        small_pub.ingest_raw_event(
                            {"kind": "tool", "tool": "Read", "cause": cause_alpha, "session": "shared-sess"},
                            now="2026-12-10T10:00:05.000Z",
                        )
                    stats = ls.spool_stats()
                    self.assertGreater(stats["droppedEventsTotal"], 0)
                    self.assertLessEqual(stats["spoolBytes"], 450)
                    self.assertEqual(ls.get_leg_by_cause(cause_alpha)["next_display_seq"], 9)

                    # Verify nonblocking behavior when socket is missing and spool is full!
                    full_spool = root / "full.ndjson"
                    full_spool.write_bytes(b"x" * 2048)
                    t0 = time.monotonic()
                    env_offline = {
                        **os.environ,
                        "LOOP_TURN_SESSION": "shared-sess",
                        "ITL_VIEWER_LIVE_SOCKET": str(sock_path.with_name("missing.sock")),
                        "ITL_VIEWER_LIVE_SPOOL": str(full_spool),
                        "ITL_VIEWER_LIVE_MAX_SPOOL_BYTES": "1024",
                    }
                    subprocess.run(
                        ["bash", "-c", f"source '{TOOLS_DIR / 'loop-common.sh'}' && show_progress"],
                        input=stream_lines,
                        text=True,
                        capture_output=True,
                        check=True,
                        env=env_offline,
                        cwd=root,
                    )
                    elapsed = time.monotonic() - t0
                    # Bash + Python startup exceeds 5 s under heavy disk load; a blocking hook would stall indefinitely.
                    self.assertLess(elapsed, 30.0)
                    # Spool file was NOT grown beyond max bytes!
                    self.assertEqual(full_spool.stat().st_size, 2048)

                    # Audit live outbox passes!
                    self.assertTrue(ob.verify_lane("live", lane_store=ls)["ok"])
            finally:
                receiver.close()

    @cost("tool")
    def test_cli_commands_and_independent_lane_progress(self) -> None:
        """Exercise viewer_export.py CLI (init, once, serve, status, reconcile, check) + dry-run + concurrent progress."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            authority, base_sha, traces_state, originals_home = _setup_fixture_repo(root)
            repo = authority.root
            epoch = new_epoch()
            seed_dir = _build_seed_from_repo(
                repo, authority, base_sha, root / "seed", epoch, traces_state, originals_home
            )
            outbox_root = root / "outbox"
            state_root = root / "state"
            cli = [sys.executable, str(TOOLS_DIR / "viewer_export.py")]
            common = [
                "--root", str(repo),
                "--outbox", str(outbox_root),
                "--state-root", str(state_root),
                "--env", "dev",
                "--epoch", epoch,
                "--destination", "dev-r2",
                "--traces-state-root", str(traces_state),
                "--originals-home", str(originals_home),
                "--json",
            ]

            # 1. Dry-run init creates ZERO files in outbox or state-root!
            p_dry = subprocess.run(
                [*cli, "init", "--seed", str(seed_dir), "--dry-run", *common],
                text=True, capture_output=True, check=True,
            )
            dry_out = json.loads(p_dry.stdout)
            self.assertEqual(dry_out["status"], "dry-run")
            self.assertFalse(outbox_root.exists())
            self.assertFalse(state_root.exists())

            # 2. Real init + once + serve (1 tick) + status + check.
            p_init = subprocess.run(
                [*cli, "init", "--seed", str(seed_dir), *common],
                text=True, capture_output=True, check=True,
            )
            init_out = json.loads(p_init.stdout)
            self.assertEqual(init_out["status"], "adopted")

            p_once = subprocess.run(
                [*cli, "once", "--lane", "both", *common],
                text=True, capture_output=True, check=True,
            )
            once_out = json.loads(p_once.stdout)
            self.assertIn(once_out["records"]["status"], ("noop", "emitted"))
            self.assertEqual(once_out["live"]["status"], "emitted")

            p_serve = subprocess.run(
                [*cli, "serve", "--max-ticks", "1", "--records-interval", "0.1", "--live-interval", "0.1", *common],
                text=True, capture_output=True, check=True,
            )
            self.assertEqual(json.loads(p_serve.stdout)["status"], "stopped")

            p_status = subprocess.run(
                [*cli, "status", *common],
                text=True, capture_output=True, check=True,
            )
            st_out = json.loads(p_status.stdout)
            self.assertEqual(st_out["wire"]["schema"], "in-the-loop@2")
            self.assertEqual(st_out["records"]["seedId"], init_out["seedId"])
            self.assertEqual(st_out["records"]["sourcePin"]["sha"], base_sha)
            self.assertEqual(st_out["records"]["cursor"]["lag"], 0)

            p_chk = subprocess.run(
                [*cli, "check", *common],
                text=True, capture_output=True, check=True,
            )
            self.assertTrue(json.loads(p_chk.stdout)["ok"])

            dry = subprocess.run([*cli, "serve", "--dry-run", *common], text=True,
                                 capture_output=True, check=True)
            self.assertEqual(json.loads(dry.stdout)["records"]["status"], "dry-run")
            # A blocked records read cannot prevent the first live tick.
            from viewer_export import cli as commands
            import io
            import contextlib
            entered, delivered = threading.Event(), threading.Event()
            def records_tick(**kw):
                entered.set()
                if not delivered.wait(3):
                    raise AssertionError("live tick waited behind records")
                # A temporary gap while the writer indexes an admission is a normal wait.
                return commands.records_engine.RecordsCycleResult(status="paused", paused_reason="writer catching up")
            def live_tick():
                if not entered.wait(3):
                    raise AssertionError("records and live were serialized")
                delivered.set()
            with patch.object(RecordsEngine, "run_once", side_effect=records_tick), \
                    patch.object(LivePublisher, "run_once", side_effect=live_tick), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(commands.main(["serve", "--max-ticks", "1", *common]), 0)
            self.assertTrue(delivered.is_set())


if __name__ == "__main__":
    unittest.main()
