#!/usr/bin/env python3
"""Reopen the disclosed 04/07 inputs and exercise the queue in a disposable checkout."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import contextlib
from functools import cache
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
import batch_evidence
import batch_queue
import brief_batch as batch
import brief_queue as queue
import queue_state
from test_brief_batch import WholeBrief

HERE = Path(__file__).resolve().parent
INDEX = Path("verification/experiments/pr-first-attempt-evidence/reviews.json")
AUTHOR = Path("llm-dlc/loops/in-the-loop-continuous-merged-pr-verification-brief.md")


def source_rows():
    earlier = json.loads((ROOT / INDEX).read_bytes())
    reviews = [Path(row["review"]["path"]) for row in earlier]
    for number, key in ((1775, ""), (1847, ""), (1825, "assessments/intake-07-serial-lifecycle")):
        directory, = (ROOT / "verification/projects/fasterxml/jackson-core" / str(number)).glob("*-*")
        reviews.append((directory / key / "review.json").relative_to(ROOT))
    rows = []
    for pos, review in enumerate(reviews, 1):
        doc = batch.document(ROOT / review)
        digest = batch.sha((ROOT / review).read_bytes())
        if pos <= len(earlier):
            assert digest == earlier[pos - 1]["review"]["sha256"]
        rows.append({"position": pos, "url": doc["url"], "revisions": doc["revisions"],
                     "assessment": doc.get("assessment") or "original", "review": {"path": str(review), "sha256": digest},
                     "primary": doc.get("primaryOutcome"), "sideConclusions": doc["metrics"]["sideConclusions"],
                     "jobs": [a["job"] for a in doc.get("attempts", [])],
                     "historicalPosition": earlier[pos - 1]["position"] if pos <= len(earlier) else None})
    assert len({r["url"] for r in rows}) == len(rows) == 15
    return rows


def meta(row, kind, reuse=False):
    directory = Path(row["review"]["path"]).parent
    def ref(file):
        path = directory / file
        return {"path": str(path), "sha256": batch.sha((ROOT / path).read_bytes())}
    return {**{k: row[k] for k in ("url", "revisions", "assessment")}, "kind": kind, "routingRef": ref("routing.json"),
            **({"review": row["review"]} if kind == "prior" else
               {"limits": {"seconds": 3600, "attempts": 2, "cents": 0, "sources": []},
                "prerequisites": ["the registered original deployment"], **({"setup": ref("handoff.json")} if reuse else {})})}


def section(row, pos, kind, reuse=False):
    return (f"## Case {pos}\n\n```json\n{json.dumps(meta(row, kind, reuse))}\n```\n\n"
            "### Observation\nReopen the position's registered public observation on its pinned revisions.\n\n"
            "### Control\nReopen the same publication's independent preservation control.\n").encode()


def command(root, *args):
    return subprocess.run(args, cwd=root, capture_output=True, check=True).stdout


@cache
def original_job_view():
    from project_evidence import JobOutput
    ids = set()
    for row in source_rows()[-3:]:
        directory = ROOT / Path(row["review"]["path"]).parent
        handoff = batch.document(directory / "handoff.json")
        ids.update(task["job"] for task in handoff["tasks"])
        ids.update(item["job"] for item in batch.document(ROOT / handoff["lock"])["from"])
        ids.update(row["jobs"])
        for task in handoff["tasks"]:
            receipt = batch.document(ROOT / "verification/readiness/receipts" / (task["receiptKey"] + ".json"))
            if job := (receipt.get("resolvedBy") or {}).get("job"):
                ids.add(job)
    jobs = []
    for job in sorted(ids):
        output = JobOutput(ROOT, job)
        receipt = output.receipt
        jobs.append({"id": job, "state": "collected", "case": receipt["job"]["spec"].get("case"),
                     "result": {"where": "collected", "status": receipt["status"], "sourceCommit": receipt["sourceCommit"]}})
    return {"jobs": jobs}


@contextlib.contextmanager
def host(rows, name):
    rig = WholeBrief()
    options = [{k: row[k] for k in ("url", "assessment", "revisions")} for row in rows]
    rig.open_queue(options, initial=None)
    with contextlib.ExitStack() as stack:
        stack.callback(rig.doCleanups)
        root = rig.root
        (root / ".gitignore").write_text("llm-dlc/loop-summaries/\nverification/.state/\n")
        for row in rows:
            case = Path(row["review"]["path"]).parent
            for leaf in ("comparison.json", "routing.json", "review.json", "handoff.json"):
                src = ROOT / case / leaf
                if src.is_file():
                    dest = root / case / leaf
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(src, dest)
        command(root, "jj", "git", "init", "--colocate", ".")
        command(root, "jj", "commit", "-m", "Disclosed review inputs for an isolated queue rehearsal")
        def line(current):
            return command(current, "jj", "--ignore-working-copy", "log", "--no-graph", "-r", "@-", "-T", "commit_id").decode()
        def committed(current, path, revision=None):
            result = subprocess.run(["git", "show", f"{revision or line(current)}:{path}"], cwd=current, capture_output=True)
            return result.stdout if not result.returncode else None
        def commit(current, paths, title, body):
            if changed := queue.changed(current, paths):
                command(current, "jj", "commit", "-m", title, "--", *changed)
        for attr, fn in (("line", line), ("commit", commit), ("landed_bytes", committed)):
            stack.enter_context(mock.patch.object(queue, attr, fn))
        qualified = {}
        actual_setup = batch_evidence.verified_setup
        actual_review = batch_evidence.verified_review
        view = original_job_view
        def archive(check, current, plan, ref, ignored):
            assert (current / ref["path"]).read_bytes() == (ROOT / ref["path"]).read_bytes()
            key = (check.__name__, ref["sha256"], plan["inputKey"])
            if key not in qualified:
                qualified[key] = check(ROOT, plan, ref, view)
            return qualified[key]
        stack.enter_context(mock.patch.object(batch_evidence, "verified_setup", lambda *args: archive(actual_setup, *args)))
        stack.enter_context(mock.patch.object(batch_evidence, "verified_review", lambda *args: archive(actual_review, *args)))
        rig.add(name)
        yield rig


def instant_counts(rig):
    return dict(Counter(stage for stage, run in rig.starts))


def next_until(rig, condition):
    for _ in range(16):
        if condition():
            return
        result = rig.next()
    raise RuntimeError(f"watcher stopped at {result.get('briefPhases')}")


def historical(rows):
    trace = []
    with host(rows, "disclosed-15") as rig:
        entry = rig.entry("disclosed-15")
        dest = rig.root / entry["brief"]
        folder = dest.parent
        rig.next()
        owner = rig.starts[0][1]
        parts = [section(row, row["position"], "prior" if row["position"] <= 12 else "work",
                         reuse=row["position"] == 15) for row in rows]
        dest.write_bytes(b"# Disclosed replay\n" + b"".join(reversed(parts[:14])))
        rig.next()
        pending = rig.cli("status", "disclosed-15")[0]["phases"]["generate"]["missing"]
        assert pending == [15] and instant_counts(rig) == {"generate": 1}
        trace.append({"event": "14 case sections present", "missing": pending, "starts": instant_counts(rig)})
        dest.write_bytes(dest.read_bytes() + parts[-1])
        rig.stops(owner)
        next_until(rig, lambda: "setup" in instant_counts(rig))
        generation = batch.generation(folder)
        setup = rig.starts[-1][1]
        def row(pos, phase, event, after=None, view=None):
            return batch_evidence.record(rig.root, folder, generation["positions"][pos - 1], phase, event,
                                         by=rig.starts[-1][1], now=queue.now(), view=view or (lambda: {"jobs": []}), after=after)
        row(13, "setup", {"state": "withheld", "route": "stand-in prolonged packaging setup", "owner": "repository operator",
                          "firstBlocker": "the stand-in setup lacks permission for the packaging input",
                          "retryWhen": "new permission for the named packaging input"})
        rig.budget.outstanding = ["rehearsal-held-job"]
        wait_started = time.monotonic()
        attempt = row(14, "setup", {"state": "attempt", "route": "reopen the original three task receipts",
                                    "requestSha256": rows[13]["review"]["sha256"], "reservedCents": 0, "sources": []})
        waiting = row(14, "setup", {"state": "waiting", "jobs": rig.budget.outstanding}, attempt["seal"])
        rig.stops(setup)
        rig.next()
        assert "domain" not in instant_counts(rig)
        trace.append({"event": "one required job outstanding", "states": rig.cli("status", "disclosed-15")[0]["phases"]["setup"]["counts"],
                      "starts": instant_counts(rig), "withheld": 13, "pending": 14, "reusedSetup": 15})
        rig.budget.outstanding, rig.budget.returned = [], ["rehearsal-held-job"]
        rig.next()
        setup_wait = time.monotonic() - wait_started
        assert len(queue.single_run.Run(rig.root, setup).read()["legs"]) == 2
        row(14, "setup", {"state": "ready", "handoff": meta(rows[13], "work", True)["setup"]}, waiting["seal"],
            lambda: {"jobs": [{"id": "rehearsal-held-job", "state": "collected"}]})
        rig.budget.returned = []
        rig.stops(setup)
        next_until(rig, lambda: bool(batch.receipt(folder, "setup")))
        setup_sealed = time.monotonic()
        next_until(rig, lambda: "domain" in instant_counts(rig))
        lead = time.monotonic() - setup_sealed
        sealed = batch.receipt(folder, "setup")
        assert len(sealed["positions"]) == 15 and sealed["ready"] == [14, 15] and sealed["withheld"] == [13]
        trace.append({"event": "domain admitted", "input": sealed["seal"], "ready": sealed["ready"],
                      "withheld": sealed["withheld"], "denominator": 15, "starts": instant_counts(rig)})
        domain = rig.starts[-1][1]
        domain_job = "rehearsal-domain-job"
        flight = row(14, "domain", {"state": "waiting", "jobs": [domain_job]})
        row(15, "domain", {"state": "reviewed", "review": rows[14]["review"]})
        trace.append({"event": "reopened position 15 while position 14 awaited its job", "sha256": rows[14]["review"]["sha256"]})
        rig.budget.outstanding = [domain_job]
        rig.stops(domain)
        rig.next()
        rig.next()
        assert len(queue.single_run.Run(rig.root, domain).read()["legs"]) == 1
        rig.budget.outstanding, rig.budget.returned = [], [domain_job]
        with ThreadPoolExecutor(max_workers=2) as watchers:
            list(watchers.map(lambda _: rig.next(), range(2)))
        assert len(queue.single_run.Run(rig.root, domain).read()["legs"]) == 2
        row(14, "domain", {"state": "reviewed", "review": rows[13]["review"]}, flight["seal"],
            lambda: {"jobs": [{"id": domain_job, "state": "collected"}]})
        trace.append({"event": "same domain owner returned to position 14", "sha256": rows[13]["review"]["sha256"],
                      "session": queue.single_run.Run(rig.root, domain).read()["session"], "job": domain_job, "resumePolls": 2})
        rig.budget.returned = []
        rig.stops(rig.starts[-1][1])
        next_until(rig, lambda: rig.entry("disclosed-15")["state"] == "done")
        final = batch.receipt(folder, "domain")
        rig.next()
        assert batch.receipt(folder, "domain") == final and len(batch.history(folder, "domain")) == 1
        assert all(batch.sha((ROOT / r["review"]["path"]).read_bytes()) == r["review"]["sha256"] for r in rows)
        return {"positions": rows, "timeline": trace, "controllerStarts": instant_counts(rig), "setupContinuations": 1, "domainContinuations": 1,
                "actualProviderSessions": dict.fromkeys(batch.STAGES, 0), "newRunnerJobs": 0, "providerCostUsd": 0,
                "restoredSetupTasks": 6, "logAdoptionBytes": 0, "caseCostAllocation": "none",
                "setupWaitSeconds": round(setup_wait, 3), "preparationLeadSeconds": round(lead, 3), "freshEvidencePRs": 0,
                "freshProofs": 0, "freshRefutations": 0, "withheldPositions": [13], "priorResults": 12,
                "reopenedReviews": 2, "firstOutcomesPreserved": 15}


def external(rows, destination):
    source = (ROOT / AUTHOR).read_bytes()
    with host(rows, "reviewed-two") as rig:
        ref = rig.entry("reviewed-two")["wholeBrief"]
        folder = rig.root / ref["path"]
        (rig.root / "reviewed.md").write_bytes(source)
        plans = []
        for pos, (row, tag) in enumerate(zip(rows, ("Core #1846 and #1847", "Core #1825")), 1):
            excerpt, = [line for line in source.decode().splitlines() if line.startswith(f"| {tag} |")]
            observation, control = (
                ("Requalify namespace, original inputs, deployment, caller and token history, including an excluded sibling.",
                 "including an excluded sibling") if pos == 1 else
                ("Register BufferRecycler pool linking/release, competing operations, lifecycle property and schedule bounds.",
                 "Distinguish a witnessed interleaving from schedule coverage."))
            plans.append({**meta(row, "work", True), "position": pos, "file": "reviewed.md", "section": excerpt,
                          "observation": observation, "control": control})
        packet = rig.root / "packet.json"
        packet.write_bytes(batch.encoded({"files": ["reviewed.md"], "positions": plans}))
        args = ("import", "reviewed-two", packet, "--revision", ref["revision"], "--author", "Operator-supplied brief 07",
                "--source", str(AUTHOR))
        preview = rig.cli(*args, "--preview")
        assert preview["state"] == "complete"
        result = rig.cli(*args)
        assert rig.cli(*args)["receipt"] == result["receipt"]
        next_until(rig, lambda: bool(batch.receipt(folder, "setup")))
        prepared = time.monotonic()
        next_until(rig, lambda: bool(rig.starts))
        lead = time.monotonic() - prepared
        assert instant_counts(rig) == {"domain": 1}
        opened = rig.cli("inspect", folder, "--position", 1)
        assert plans[0]["control"] in opened["instructions"] and "excluded sibling" in opened["instructions"]
        archive = command(rig.root, "git", "archive", queue.line(rig.root), ref["path"])
        with tempfile.TemporaryDirectory() as temp:
            clean = Path(temp)
            with tarfile.open(fileobj=io.BytesIO(archive)) as snapshot:
                snapshot.extractall(clean, filter="data")
            restored = json.loads(command(clean, sys.executable, str(ROOT / "llm-dlc/tools/brief_queue.py"),
                                          "--root", str(clean), "batch", "inspect", ref["path"], "--position", "1"))
            assert restored == opened
        if destination:
            destination.mkdir(parents=True, exist_ok=True)
            (destination / "external-generation.tar.gz").write_bytes(gzip.compress(archive, mtime=0))
        return {"receipt": result["receipt"], "source": str(AUTHOR), "sourceSha256": batch.sha(source),
                "returnedSeal": result["receipt"]["seal"], "canonicalRehearsalCommit": result["landedRevision"],
                "restoreDirectory": ref["path"], "observedInDomain": opened["instructions"], "cleanCheckoutMatched": True,
                "controllerStarts": instant_counts(rig), "actualProviderSessions": dict.fromkeys(batch.STAGES, 0),
                "newRunnerJobs": 0, "restoredSetupTasks": 6, "logAdoptionBytes": 0, "factoryGenerationUsd": 0,
                "setupWaitSeconds": 0, "preparationLeadSeconds": round(lead, 3),
                "externalUsd": None, "landingAgentUsd": None}


def preparation(rows):
    trace = []
    with host(rows, "current-01") as rig:
        root = rig.root
        def selected(name):
            return rig.entry(name)
        def queued(name, members, **settings):
            path = root / (name + ".md")
            path.write_text("# Later commission\n\n" + "\n".join(r["url"] for r in members))
            opts = {"positions": [{k: r[k] for k in ("url", "assessment", "revisions")} for r in members], **settings}
            return queue.add(root, path, name, over={"proofMode": batch.MODE}, roster=opts)
        def packet(name, members, modes):
            dest = root / selected(name)["brief"]
            dest.write_bytes(b"# Aggregate plans\n" + b"".join(section(r, i, kind, reuse)
                             for i, (r, (kind, reuse)) in enumerate(zip(members, modes), 1)))
            return dest
        def approved(name, members, modes):
            path = packet(name, members, modes)
            return rig.cli("import", name, path, "--revision", selected(name)["wholeBrief"]["revision"],
                           "--author", "rehearsal fixture")["receipt"]["seal"]
        selections = {"later-02": [rows[12], rows[0]], "later-05": [rows[14], rows[1]],
                      "later-06": rows[2:4], "later-08": [rows[13], rows[4]], "later-12": rows[5:7]}
        for name, items in selections.items():
            queued(name, items, allReady=name == "later-02",
                   after={"generate": ["current-01"]} if name == "later-12" else {"domain": ["current-01"]})
        for name in ("later-05", "later-08"):
            approved(name, selections[name], [("work", name == "later-05"), ("prior", False)])
        rig.cli("prepare", "--all", "--phase", "both")
        with queue.locked(root) as data:
            queue_state.set_queue_fields(data, assembly=queue.proof_line.configured({"sessions": 8, "generate": 3, "setup": 3}))
            queue_state.transition(data, "hold", "person", "rehearsal global hold", record={
                "by": "operator", "since": queue.now(), "reason": "hold for log fixes"})
        rig.next()
        assert not rig.starts
        trace.append({"event": "global hold", "starts": 0, "turn": queue.families.active(queue.read(root))})
        with queue.locked(root) as data:
            queue_state.transition(data, "resume", "person", "release rehearsal hold")
        next_until(rig, lambda: "setup" in selected("later-08")["runs"] and "generate" in selected("later-06")["runs"])
        for name in ("later-02", "later-06"):
            packet(name, selections[name], [("work" if name == "later-02" else "prior", False), ("prior", False)])
            rig.stops(selected(name)["runs"]["generate"])
        next_until(rig, lambda: "setup" in selected("later-02")["runs"] and
                   batch.receipt(root / selected("later-06")["wholeBrief"]["path"], "setup"))
        folder = root / selected("later-02")["wholeBrief"]["path"]
        plan = batch.generation(folder)["positions"][0]
        hold = {"state": "withheld", "route": "prolonged #1775 packaging setup", "owner": "source operator",
                "firstBlocker": "fixture denies the missing package input", "retryWhen": "operator supplies the package"}
        batch_evidence.record(root, folder, plan, "setup", hold, by="stand-in setup owner", now=queue.now(), view=None)
        rig.stops(selected("later-02")["runs"]["setup"])
        run8 = selected("later-08")["runs"]["setup"]
        old8 = root / selected("later-08")["wholeBrief"]["path"]
        plan8 = batch.generation(old8)["positions"][0]
        attempt = batch_evidence.record(root, old8, plan8, "setup", {"state": "attempt", "requestSha256": plan8["inputKey"],
            "route": "verify the transferred inventories", "sources": [], "reservedCents": 0}, by=run8, now=queue.now(), view=None)
        held8 = batch_evidence.record(root, old8, plan8, "setup", {"state": "waiting", "jobs": ["fixture-transfer-job"]},
                                      by=run8, now=queue.now(), view=None, after=attempt["seal"])
        rig.stops(run8)
        begun_wait = time.monotonic()
        rig.budget.outstanding = ["fixture-transfer-job"]
        rig.next()
        rig.budget.outstanding = []
        waited = time.monotonic() - begun_wait
        next_until(rig, lambda: bool(batch.receipt(folder, "setup")))
        assert batch.receipt(folder, "setup")["state"] == "blocked"
        assert not selected("later-12")["runs"]
        assert queue.families.active(queue.read(root)) == "current-01"
        trace.append({"event": "independent preparation barriers", "turn": "current-01", "briefs": {
            n: {phase: status["state"] for phase, status in rig.cli("status", n)[0]["phases"].items()}
            for n in selections}})
        before = list(rig.starts)
        rig.next()
        rig.next()
        assert rig.starts == before
        atomic = batch_evidence.record(root, old8, plan8, "setup",
            {"state": "ready", "handoff": meta(selections["later-08"][0], "work", True)["setup"]},
            by=run8, now=queue.now(), view=lambda: {"jobs": [{"id": "fixture-transfer-job", "state": "collected"}]},
            after=held8["seal"])
        rig.stops(run8)
        next_until(rig, lambda: batch.receipt(old8, "setup"))
        old_gen = batch.generation(old8)
        previous = selected("later-08")["wholeBrief"]["revision"]
        changed_rows = [{k: r[k] for k in ("url", "assessment", "revisions")} for r in selections["later-08"]]
        changed_rows[1]["revisions"] = dict(changed_rows[1]["revisions"], fix="e" * 40)
        changed = root / "changed-pins.json"
        changed.write_bytes(batch.encoded({"positions": changed_rows, "after": {"domain": ["current-01"]}}))
        revised = rig.cli("revise", "later-08", "--roster", changed, "--revision", previous,
                          "--reason", "Isolated wrong-fix control for position two")
        assert revised["changed"] == [2]
        new_folder = root / selected("later-08")["wholeBrief"]["path"]
        ordinary = section(selections["later-08"][0], 1, "work")
        wrong = root / "wrong.md"
        wrong.write_bytes(b"# Old pins\n" + ordinary + section(selections["later-08"][1], 2, "prior"))
        args = ("import", "later-08", wrong, "--revision", revised["revision"], "--author", "rehearsal fixture")
        assert any("pins" in d for d in rig.cli(*args, "--preview")["errors"])
        row2 = {**changed_rows[1], "kind": "withheld", "owner": "comparison resolver", "reason": "wrong-fix control",
                "retryWhen": "supply the authorized comparison", "routing": {"schema": "project-routing/v1",
                "url": changed_rows[1]["url"], "revisions": changed_rows[1]["revisions"], "decision": "open"}}
        wrong.write_bytes(b"# Amended input\n" + ordinary + b"## Case 2\n\n```json\n" + json.dumps(row2).encode() + b"\n```\n")
        rig.cli(*args)
        next_until(rig, lambda: batch.receipt(new_folder, "setup"))
        revised_setup = batch.receipt(new_folder, "setup")
        assert revised_setup["positions"][0]["rowSeal"] == atomic["seal"] and revised_setup["withheld"] == [2]
        assert old_gen["positions"][0]["inputKey"] == batch.generation(new_folder)["positions"][0]["inputKey"]
        trace.append({"event": "altered position two rejects its old pins", "oldRoster": previous, "newRoster": revised["revision"],
                      "unchangedPositionOneSetup": atomic["seal"], "withheld": [2], "additionalSetupStarts": 0})
        with contextlib.redirect_stdout(io.StringIO()):
            assert queue.main(["move", "later-05", "--before", "later-02"], root) == 0
        ready = root / selected("later-05")["wholeBrief"]["path"]
        ready_seal = batch.receipt(ready, "setup")["seal"]
        packet("current-01", rows, [("prior", False)] * len(rows))
        rig.stops(selected("current-01")["runs"]["generate"])
        next_until(rig, lambda: "domain" in selected("later-05")["runs"])
        assert batch.receipt(ready, "setup")["seal"] == ready_seal
        assert set(selected("later-05")["runs"]) == {"domain"}
        import datetime
        lead = (datetime.datetime.fromisoformat(selected("later-05")["wholeBrief"]["claims"]["domain"]["at"]) -
                datetime.datetime.fromisoformat(batch.receipt(ready, "setup")["at"])).total_seconds()
        trace.append({"event": "operator reorder then domain admission", "turn": queue.families.active(queue.read(root)),
                      "brief": "later-05", "setupSeal": ready_seal, "repeatPreparationStarts": 0})
        return {"laterBriefs": 5, "timeline": trace, "controllerStarts": instant_counts(rig),
                "actualProviderSessions": dict.fromkeys(batch.STAGES, 0), "newRunnerJobs": 0, "providerCostUsd": 0,
                "logAdoptionBytes": 0, "restoredSetupTasks": 6, "setupWaitSeconds": round(waited, 3),
                "preparationLeadSeconds": lead, "freshProofs": 0, "freshRefutations": 0}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, help="save the trace and portable external receipt in this directory")
    parser.add_argument("--trial", choices=("historical", "external", "preparation", "all"), default="all")
    parser.add_argument("--jj", type=Path, help="installed jj executable available to a non-login runner")
    parser.add_argument("--jj-sha256", help="required digest when selecting an explicit runner tool")
    args = parser.parse_args()
    rows = source_rows()
    started = time.monotonic()
    trials = {"historical": lambda: historical(rows), "external": lambda: external(rows[-2:], args.output),
              "preparation": lambda: preparation(rows)}
    result = {"schema": "whole-brief-rehearsal/v1", "transport":
              "isolated queue and jj line, stand-in provider and pending-job notification, original collector inputs"}
    with tempfile.TemporaryDirectory(prefix="brief-phase-tools-") as tools:
        if args.jj or args.jj_sha256:
            if not args.jj or not args.jj.is_file() or not os.access(args.jj, os.X_OK):
                parser.error("--jj needs the installed executable")
            with args.jj.open("rb") as source:
                digest = hashlib.file_digest(source, "sha256").hexdigest()
            if args.jj_sha256 != digest:
                parser.error("the installed jj executable differs from the requested SHA-256")
            (Path(tools) / "jj").symlink_to(args.jj.resolve())
            result["runnerTool"] = {"sha256": digest, "version": command(HERE, str(args.jj), "--version").decode().strip()}
        with mock.patch.dict(os.environ, {"PATH": tools + os.pathsep + os.environ["PATH"],
                                          "JJ_USER": "Whole-brief rehearsal", "JJ_EMAIL": "rehearsal@localhost"}):
            for name, trial in trials.items():
                if args.trial in ("all", name):
                    result[name] = trial()
    result["elapsedSeconds"] = round(time.monotonic() - started, 3)
    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / "barriers.json").write_bytes(batch.encoded(result))
    print(json.dumps({name: result[name]["controllerStarts"] for name in trials if name in result} |
                     {"elapsedSeconds": result["elapsedSeconds"]}))


if __name__ == "__main__":
    main()
