"""Select independent projection work from the paths and collector records of a landed revision."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from factory.landing.commit_writer import LINE, WriterError, key
from promotion_records import layout
from factory.base.places import scratch
import writer_review_inputs


METRICS_WINDOW = 30 * 60
ENGINE_COST_INPUT = re.compile(r"engine/(?:(?!target/)[^/]+/)?(?:Cargo\.toml|(?:src|tests)/.+\.rs)")
SESSION_INPUT = re.compile(
    r"llm-dlc/(?:traces/([A-Za-z0-9_-]+)/(?:manifest\.json|runs/[^/]+\.md)|session-notes/([A-Za-z0-9_-]+)\.md)$"
)
SHARED_INPUTS = {
    "llm-dlc/pricing.json", "llm-dlc/standing-sessions.json",
    "llm-dlc/summary-template.md", "llm-dlc/traces-readme-template.md",
    "factory/older/sync.py", "llm-dlc/tools/codex_rollout.py", "llm-dlc/tools/agy_transcript.py",
    "llm-dlc/tools/metrics.py", "llm-dlc/tools/trace_publisher.py", "llm-dlc/tools/session_table.py",
    "llm-dlc/tools/redaction_rules.py", "llm-dlc/tools/redactor.py",
}


def script_paths(authority, revisions, paths, *, limit=150):
    """Match jobs/script_inventory.py:scripts, including the old side of a removal or mode change."""
    eligible = {p for p in paths if p.startswith("verification/")
                and not p.startswith(("verification/jobs/", "verification/results/"))}
    scripts = {p for p in eligible if p.endswith((".py", ".sh"))}
    candidates = eligible - scripts
    for revision in filter(None, revisions):
        for name, (mode, kind, _) in writer_review_inputs.entries(authority, revision, candidates, limit=limit):
            if mode == b"100755" and kind == b"blob":
                scripts.add(name)
    return scripts


def _is_verification_script(authority, revisions, path):
    return path in script_paths(authority, revisions, [path])


def wanted(authority, event):
    """The reviews and projections that a landing asks for, and what it leaves unclear. This reads the landed files and
    changes nothing, so a recorded landing can be asked again (`replays/landings`)."""
    revision = event["after"]
    paths = event["evidence"].get("changedPaths", [])
    projection = event.get("submission", "").startswith("projection/")
    reviews, consumers, registrations = [], set(), []
    if not projection and script_paths(authority, (revision, event.get("before")), paths):
        consumers.add("script-inventory")
    for path in paths:
        if (found := layout.result_id_of(path)) and found[1] == "result.json":
            # An output below the receipt directory may itself be named result.json.
            job = found[0]
            blob = authority.command("cat-file", "blob", revision + ":" + path)
            if blob.returncode:
                if not authority.call("ls-tree", revision, "--", path):
                    continue  # removed from this revision
                raise ValueError("cannot read the landed result at " + path)
            raw = blob.stdout
            result = json.loads(raw)
            if result.get("id") != job:
                raise ValueError("collector path and receipt identify different jobs")
            spec = (result.get("job") or {}).get("spec", {})
            labels = spec.get("labels") or {}
            # A policy fork reruns the pinned worker, including its original
            # output layout. Its receipt belongs to the experiment alone.
            capabilities = labels.get("capability") if isinstance(labels, dict) else None
            if isinstance(capabilities, list) and "factory-policy-review" in capabilities:
                continue
            cases = {
                name.split("/runs/")[0]
                for out in result.get("outputs", ())
                if (name := out.get("path", "")).startswith("verification/projects/") and "/runs/" in name
            }
            declared = labels.get("proof-case", []) if isinstance(labels, dict) else []
            for name in [declared] if isinstance(declared, str) else declared:
                if isinstance(name, str) and name.startswith("verification/projects/"):
                    cases.add(name)
            # Nested caller outputs belong to their assessment. Carry the
            # original identity even when the receipt precedes registration.
            receipt = hashlib.sha256(raw).hexdigest()
            linked = {case: str(parent) for case in cases if (parent := writer_review_inputs.linked_assessment(case))}
            for case in sorted(cases.difference(linked.values())):
                record = {"case": linked.get(case, case), "job": job, "receipt": receipt}
                if case in linked:
                    record.update(caller=case, callerEntry=spec.get("case"))
                reviews.append(record)
        elif path.startswith("verification/projects/") and path.endswith(("/comparison.json", "/plan.json")):
            registrations.append(path)
        if projection:
            # Number allocation can change VF-065 citations independently of the original landing.
            if path == "verification/findings.md":
                consumers.add("candidate-page")
            continue
        if path.startswith(("verification/test-costs/", "lib/tests/")) or ENGINE_COST_INPUT.fullmatch(path):
            consumers.add("test-costs")
        if (path in ("verification/review-candidates.json", "verification/findings.md")
                or path.startswith("verification/projects/") and path.endswith(("/review.json", "/comparison.json", "/plan.json", "/judgments.json", "/release.json"))):
            consumers.add("candidate-page")
        if path == "verification/findings.md":
            consumers.add("finding-numbers")
        if SESSION_INPUT.fullmatch(path) or path in SHARED_INPUTS:
            consumers.add("metrics")
    changed, problems = writer_review_inputs.changed_cases(authority, event, registrations)
    reviews.extend(changed)
    # Additional caller, control and observation files are named by approved decisions.
    # Do not reschedule the renderer for its own output or for every job collection.
    if not projection and "candidate-page" not in consumers and any(
            path.startswith(("verification/", "examples/", "jobs/", "llm-dlc/loops/"))
            for path in paths):
        content = authority.call("ls-tree", revision, "--", "verification/review-candidates.json")
        if content and content.startswith((b"100644 blob ", b"100755 blob ")):
            doc = json.loads(authority.call("cat-file", "blob", revision + ":verification/review-candidates.json"))
            named = {p for d in (doc.get("decisions") or {}).values() if isinstance(d, dict)
                     for a in (d.get("assessments") or [])[-1:] for p in a["binding"]["files"]}
            if named.intersection(paths):
                consumers.add("candidate-page")
    return reviews, consumers, problems


def schedule(authority, event):
    revision = event["after"]
    reviews, consumers, problems = wanted(authority, event)
    with authority.ledger() as ledger, ledger.transaction():
        from publication_guard import installed
        if installed(ledger):
            consumers.add("public-projection")
        for record in reviews:
            prior_changes = ledger.db.total_changes
            ledger.fact(
                event["repository"],
                "ReviewEvidenceAvailable",
                "review/" + record["case"],
                key([event["id"], record]),
                {**record, "revision": revision},
                ["review-intake"],
            )
            if ledger.db.total_changes == prior_changes:
                continue  # Replaying an indexed cause cannot wake an already parked owner.
            ledger.db.execute(
                """UPDATE deliveries SET due=0,state='pending' WHERE consumer='review-intake'
                AND state IN ('retry','waiting') AND event IN (SELECT id FROM events WHERE json_extract(payload,'$.aggregate')=?)""",
                ("review/" + record["case"],),
            )
        for consumer in sorted(consumers):
            request = ledger.fact(
                event["repository"],
                "ProjectionRequested",
                consumer,
                event["id"],
                {"revision": revision, "handler": consumer},
                [consumer],
            )
            if consumer == "metrics":
                # The oldest request triggers the render. Later arrivals cannot move its
                # deadline, and replay cannot reset a retry, a lease or an operator's wake.
                ledger.db.execute("""UPDATE deliveries SET due=created+?
                    WHERE event=? AND consumer='metrics' AND state='pending' AND tries=0 AND due=0""",
                    (METRICS_WINDOW, request["id"]))
    return {"reviews": reviews, "projections": sorted(consumers),
            **({"ambiguousInputs": problems} if problems else {})}


def _materialize_candidates(authority, revision, directory):
    import judged_results
    import review_candidates
    from factory.landing import writer_outputs

    listing = (
        authority.call("ls-tree", "-r", "--name-only", "-z", revision, "--", "verification/projects")
        .decode()
        .split("\0")
    )
    judged = [p for p in listing if p.endswith("/" + judged_results.FILE)]
    paths = [p for p in listing if p.endswith(("/comparison.json", "/review.json", "/handoff.json", "/plan.json"))]
    writer_outputs.materialize(
        authority, revision, [*paths, *judged, review_candidates.DECISIONS, review_candidates.REGISTER_PAGE], directory
    )
    cases = [case for path in judged if (directory / (case := path.rpartition("/")[0]) / "review.json").is_file()]
    writer_outputs.materialize(
        authority, revision, set().union(*(judged_results.material(directory, case, listing) for case in cases)), directory
    )
    writer_outputs.materialize(authority, revision, review_candidates.confirmation.references(directory), directory)


def candidate_outputs(authority, revision, directory):
    """The page of findings, and first the judgments that landed with their cases."""
    import judged_results
    import review_candidates

    _materialize_candidates(authority, revision, directory)
    decisions = directory / review_candidates.DECISIONS
    before = decisions.read_bytes() if decisions.is_file() else None
    for case, lacking in judged_results.recorded(directory).items():
        print(f"writer: {case} is judged and not recorded: {'; '.join(lacking)[:400]}", file=sys.stderr)
    after = decisions.read_bytes() if decisions.is_file() else None
    return {review_candidates.PAGE: review_candidates.render(directory).encode(), **({review_candidates.DECISIONS: after} if after != before else {})}


def finding_outputs(authority, revision, folder):
    from factory.landing import finding_numbers
    from factory.landing import writer_outputs

    if authority.command("cat-file", "-e", revision + ":" + finding_numbers.PAGE).returncode != 0:
        return None
    # Search the pinned tree, including stale citations outside the findings page.
    excluded = [":!" + prefix.rstrip("/") for prefix in finding_numbers.KEPT]
    found = authority.command("grep", "-IlzF", "-e", finding_numbers.PREFIX, revision, "--", ".", *excluded)
    if found.returncode not in (0, 1):
        raise WriterError("could not enumerate finding citations on the admitted tree")
    candidates = {path.removeprefix(revision + ":") for path in found.stdout.decode().split("\0") if path}
    candidates.add(finding_numbers.PAGE)
    regular = set()
    ordered = sorted(candidates)
    for i in range(0, len(ordered), 150):
        listed = authority.call("--literal-pathspecs", "ls-tree", "-z", revision, "--", *ordered[i : i + 150])
        for row in filter(None, listed.split(b"\0")):
            meta, raw = row.split(b"\t", 1)
            mode, kind, _oid = meta.decode().split()
            if mode in ("100644", "100755") and kind == "blob":
                regular.add(raw.decode())
    writer_outputs.materialize(authority, revision, [*sorted(regular), finding_numbers.MAP], folder)
    result = finding_numbers.number(folder, citations=sorted(regular))
    outputs = result["files"] + ([finding_numbers.MAP] if result["numbered"] else [])
    return {path: (folder / path).read_bytes() for path in outputs}


def _tree_entries(authority, revision):
    tracked_entries, regular_paths = [], set()
    for row in filter(None, authority.call("ls-tree", "-r", "-z", revision).split(b"\0")):
        meta, raw = row.split(b"\t", 1)
        mode, kind, _oid = meta.decode().split()
        path = raw.decode()
        tracked_entries.append(path + ("\0x" if mode == "100755" else ""))
        if mode in ("100644", "100755") and kind == "blob":
            regular_paths.add(path)
    return tracked_entries, regular_paths


def script_outputs(authority, revision, folder):
    from factory.landing import writer_outputs

    if authority.command("cat-file", "-e", revision + ":jobs/script_inventory.py").returncode != 0:
        return None
    jobs_dir = str(Path(__file__).resolve().parents[2] / "jobs")
    if jobs_dir not in sys.path:
        sys.path.insert(0, jobs_dir)
    import script_inventory

    tracked_entries, regular_paths = _tree_entries(authority, revision)
    names = script_inventory.scripts(tracked_entries)
    bases = sorted({Path(name).name for name in names})
    page_hits = {}
    if bases:
        cmd = ["grep", "-o", "-I", "-F", "-z"]
        for base in bases:
            cmd += ["-e", base]
        cmd += [
            revision,
            "--",
            "*.md",
            "*.json",
            "*.toml",
            "*.yml",
            "*.yaml",
            *(f":!{prefix.rstrip('/')}" for prefix in (*script_inventory.RECORDS, "llm-dlc/traces/")),
            ":!verification/scripts.md",
            ":!verification/scripts.json",
        ]
        found = authority.command(*cmd)
        if found.returncode not in (0, 1):
            raise WriterError("could not enumerate script callers on the admitted tree")
        if found.returncode == 0:
            prefix = revision + ":"
            for line in found.stdout.decode(errors="replace").splitlines():
                rev_path, sep, base = line.partition("\0")
                if sep:
                    path = rev_path.removeprefix(prefix)
                    if path in regular_paths:
                        page_hits.setdefault(path, set()).add(base)
    needed = [
        path
        for path in regular_paths
        if (path.startswith("verification/results/") and path.endswith("/index.json"))
        or (path.startswith("verification/jobs/") and path.endswith(".json"))
        or (not path.startswith((*script_inventory.RECORDS, "llm-dlc/traces/")) and path.endswith((".py", ".sh")))
        or path in page_hits
    ]
    writer_outputs.materialize(authority, revision, needed, folder)
    doc = script_inventory.inventory(folder, files=tracked_entries, page_hits=page_hits)
    return {
        "verification/scripts.json": (json.dumps(doc, indent=1) + "\n").encode(),
        "verification/scripts.md": (script_inventory.render(doc) + "\n").encode(),
    }


def test_costs_outputs(authority, revision, folder):
    from factory.landing import writer_outputs

    for required in ("verification/test-costs/baseline.json.gz", "lib/tools/test_costs.py"):
        if authority.command("cat-file", "-e", revision + ":" + required).returncode != 0:
            return None
    _, regular_paths = _tree_entries(authority, revision)
    needed = []
    for path in regular_paths:
        if path in ("lib/Cargo.toml", "lib/tests/costs.json") or path.startswith("verification/test-costs/"):
            needed.append(path)
        elif (path.startswith(("lib/src/", "lib/tests/")) and path.endswith(".rs")) or ENGINE_COST_INPUT.fullmatch(path):
            needed.append(path)
        elif path.endswith(".py") and not path.startswith(("verification/jobs/", "verification/results/", "llm-dlc/traces/")):
            parts = path.split("/")
            if not (parts[0] == "examples" and len(parts) > 2 and parts[1][:1].isdigit()):
                needed.append(path)
    writer_outputs.materialize(authority, revision, needed, folder)
    done = subprocess.run(
        [sys.executable, "lib/tools/test_costs.py", "estimate"],
        cwd=folder,
        capture_output=True,
        text=True,
        env={**{k: v for k, v in os.environ.items() if not k.startswith("ITL_EVENT_")}, "TMPDIR": str(folder.parent)},
    )
    if done.returncode:
        raise WriterError("test-costs renderer failed: " + (done.stderr or done.stdout)[-400:])
    return {"lib/tests/costs.json": (folder / "lib/tests/costs.json").read_bytes()}


def metric_sessions(paths):
    """None requests a full render when a common input changed."""
    if SHARED_INPUTS.intersection(paths):
        return None
    return sorted({match[1] or match[2] for path in paths if (match := SESSION_INPUT.fullmatch(path))})


def metric_scope(authority, ledger, original, before):
    # The previous successfully published input covers all earlier requests,
    # including those delivered late. A retry must still include intervening edits.
    prior = ledger.db.execute("SELECT payload FROM views WHERE aggregate='projection/metrics'").fetchone()
    since = json.loads(prior[0])["input"] if prior else authority.baseline()["after"]
    if prior and authority.ancestor(original, since):
        return {"state": "covered", "revision": since}
    return {"sessions": metric_sessions(authority.changes(since, before))}


def _awaiting_private_transfer(services, authority, ledger, before, sessions, *, dependency=False):
    """Ensure every cut needed by this metrics delta has been assembled into the ordinary archive."""
    import artifacts

    if artifacts.off():
        return None
    rows = ledger.db.execute(
        """SELECT e.payload FROM deliveries d JOIN events e ON e.id=d.event
        WHERE d.consumer='private-transfer' AND d.state!='done' AND e.kind='CommitLanded'"""
    ).fetchall()
    if not rows:
        return None
    reader = None
    target = set(sessions) if sessions is not None else None
    for row in rows:
        landed = json.loads(row[0])
        after = landed.get("after")
        if not after or not authority.ancestor(after, before):
            continue
        for cut in landed.get("evidence", {}).get("bindings", []):
            if not cut.get("cutId"):
                continue
            sid, sha = cut["session"], cut["sha256"]
            if target is not None and sid not in target:
                continue
            reader = reader or services.traces.trace_reader(bound=services)
            if reader.gzip_size(sid, sha, {sha: {"cutId": cut["cutId"]}}) is None:
                return (landed["id"], f"{sid} {sha[:12]}") if dependency else f"{sid} {sha[:12]}"
    return None


def render(services, authority, event):
    from factory.landing import writer_outputs
    from factory.landing.writer_commit import preparation

    name, original = event["handler"], event["revision"]
    if not authority.ancestor(original, authority.ref(LINE)):
        raise WriterError("projection source has left the canonical line")
    # An unrelated admission can move the line while this renderer is working. Render once again at that
    # generation on retry, and use the canonical compare-and-swap for the visibility change.
    before = authority.ref(LINE)
    with authority.ledger() as ledger:
        if name == "script-inventory":
            needs = ledger.db.execute(
                """SELECT d.state FROM deliveries d JOIN events e ON e.id=d.event
                WHERE d.consumer='test-costs' AND json_extract(e.payload,'$.revision')=?""",
                (original,),
            ).fetchone()
            if needs and needs["state"] != "done":
                raise WriterError("waiting for the test-cost projection for " + original)
        sparse = ()
        if name == "metrics":
            scope = metric_scope(authority, ledger, original, before)
            if scope.get("state") == "covered":
                return scope
            if waiting := _awaiting_private_transfer(services, authority, ledger, before, scope["sessions"], dependency=True):
                upstream, cut = waiting
                error = WriterError("waiting for private-transfer for " + cut)
                error.upstream_event = upstream
                raise error
            sparse = ("llm-dlc", "jobs", "factory", "lib/tools", "verification/layout.py")
        if name == "finding-numbers":
            with scratch("writer-findings-") as tmp:
                files = finding_outputs(authority, before, Path(tmp))
            if files is None:
                return {"state": "not-applicable", "revision": before}
        elif name == "candidate-page":
            with scratch("writer-candidates-") as tmp:
                files = candidate_outputs(authority, before, Path(tmp))
        elif name == "script-inventory":
            with scratch("writer-scripts-") as tmp:
                files = script_outputs(authority, before, Path(tmp))
            if files is None:
                return {"state": "not-applicable", "revision": before}
        elif name == "test-costs":
            with scratch("writer-test-costs-") as tmp:
                files = test_costs_outputs(authority, before, Path(tmp))
            if files is None:
                return {"state": "not-applicable", "revision": before}
        elif name == "metrics":
            with preparation(authority.root, [before], full=False, sparse=sparse, abandon=True) as folder:
                command = ["llm-dlc/tools/sync.py", "release", "render"]
                if scope["sessions"] is not None:
                    command.extend(["--sessions", *scope["sessions"]])
                if not (folder / command[0]).is_file():
                    return {"state": "not-applicable", "revision": before}
                done = subprocess.run([sys.executable, *command], cwd=folder, capture_output=True, text=True,
                                      env={**os.environ, "TMPDIR": str(folder.parent)})
                if done.returncode:
                    raise WriterError(name + " renderer failed: " + (done.stderr or done.stdout)[-400:])
                from factory.landing.writer_workspace import jj

                outputs = [
                    n
                    for n in jj(folder, "diff", "--name-only", snapshot=True).splitlines()
                    if n in ("llm-dlc/index.json", "llm-dlc/README.md")
                    or (n.startswith("llm-dlc/traces/") and not n.endswith("/manifest.json"))
                ]
                files = {str(path): (folder / path).read_bytes() for path in outputs}
        else:
            raise WriterError("unknown projection " + name)
        submission = "projection/" + key(
            [name, original, before, {p: hashlib.sha256(v).hexdigest() for p, v in files.items()}]
        )
        result = writer_outputs.publish(
            authority, services, submission, before, files, "Render " + name.replace("-", " "), projection=name
        )
        payload = {
            "revision": result["after"],
            "input": before,
            "requested": original,
            "handler": name,
            "files": {p: hashlib.sha256(v).hexdigest() for p, v in files.items()},
        }
        covered = []
        if name == "metrics":
            # Include only unclaimed requests whose inputs this exact render contains.
            # Scheduling may have continued while rendering. Keep Git reads outside SQLite writes.
            pending = ledger.db.execute("""SELECT d.event,json_extract(e.payload,'$.revision')
                FROM deliveries d JOIN events e ON e.id=d.event
                WHERE d.consumer='metrics' AND d.state='pending' AND d.tries=0""").fetchall()
            covered = [identity for identity, revision in pending if authority.ancestor(revision, before)]
        with ledger.transaction():
            ledger.fact(event["repository"], "ViewPublished", "projection/" + name, submission, payload)
            for identity in covered:
                ledger.cover(identity, name, {"state": "covered", "revision": before})
        return payload


def classify(services, authority, args, expected=None):
    import review_candidates

    before = expected or authority.ref(LINE)
    with scratch("classify-candidate-") as tmp:
        path = Path(tmp)
        _materialize_candidates(authority, before, path)
        old = review_candidates.decisions(path)
        if args.evidence and not args.evidence.startswith("https://"):
            from factory.landing import writer_outputs

            writer_outputs.materialize(authority, before, [args.evidence.split("#", 1)[0]], path)
        rows = review_candidates.classify(
            path, args.ids, args.kind, args.why, args.by or review_candidates.who(), args.evidence, args.entry, args.at
        )
        new = review_candidates.decisions(path)
    fields = {
        "base": before,
        "decisions": {row["id"]: {"expected": old.get(row["id"]), "proposed": new[row["id"]]} for row in rows},
    }
    repo = authority.baseline()["repository"]
    logical = key(["ClassifyCandidates", fields])
    with authority.ledger() as ledger:
        cmd = ledger.issue(repo, logical, "ClassifyCandidates", "review-candidates", fields, ["classify"], select=False)
    from factory.landing import writer_effects

    event = key([repo, "ClassifyCandidates", cmd["id"]])
    with authority.ledger() as ledger:
        ledger.retry(event, "classify")
    receipts = writer_effects.work(
        authority, "classify", lambda e: apply_decisions(services, authority, e), event=event
    )
    with authority.ledger() as ledger:
        settled = ledger.command(logical)
    if settled["state"] != "completed":
        raise review_candidates.Problem(f"classification {logical} is pending: {receipts}")
    return rows


def choose(services, authority, ident, choice, why, issue=None):
    """Build a filing choice from the canonical writer line so recent admissions are visible."""
    import finding_decisions
    import review_candidates
    from factory.landing import writer_outputs
    from decisions_store import person_at_terminal

    if not person_at_terminal():
        raise review_candidates.Problem("filing decisions require a person")
    before = authority.ref(LINE)
    with scratch("choose-candidate-") as tmp:
        folder = Path(tmp)
        writer_outputs.materialize(authority, before, [review_candidates.DECISIONS], folder)
        request = finding_decisions.choose(folder, ident, choice, why, issue)
    return confirm(services, authority, request, human=True)


def confirm(services, authority, request, *, human=False):
    """The same saved proposal has the same receipt, even after unrelated admissions."""
    import finding_decisions
    import review_candidates
    from factory.landing import writer_effects
    from factory.landing import writer_outputs
    from decisions_store import person_at_terminal

    if human and not person_at_terminal():
        raise review_candidates.Problem("filing decisions require a person")
    fields = {"confirmation": request, "human": human}
    repo = authority.baseline()["repository"]
    logical = key(["ClassifyCandidates", fields])
    with authority.ledger() as ledger:
        cmd = ledger.command(logical)
        if cmd and cmd["state"] == "completed":
            return cmd["answer"]
        if not cmd:
            # Refuse a bad or outdated proposal before recording a delivery. Repeat
            # validation under admission, since the line may move in the meantime.
            before = authority.ref(LINE)
            with scratch("confirm-candidate-") as tmp:
                folder = Path(tmp)
                _materialize_candidates(authority, before, folder)
                writer_outputs.materialize(authority, before, finding_decisions.files(request), folder)
                finding_decisions.apply(folder, request, review_candidates.decisions(folder), repo=authority.root, human=human)
            import finding_disclosure
            finding_disclosure.fence_prohibitions(authority, request, logical)
            cmd = ledger.issue(repo, logical, "ClassifyCandidates", "review-candidates", fields, ["classify"], select=False)
        event = key([repo, "ClassifyCandidates", cmd["id"]])
        ledger.retry(event, "classify")
    deliveries = writer_effects.work(authority, "classify", lambda e: apply_decisions(services, authority, e), event=event)
    with authority.ledger() as ledger:
        result = ledger.command(logical)
    if result["state"] != "completed":
        raise review_candidates.Problem(f"decision {logical} is pending: {deliveries}")
    return result["answer"]


def _confirmed(services, authority, cmd):
    import finding_decisions
    import review_candidates
    from factory.landing import writer_outputs

    request = cmd["payload"]["confirmation"]
    name = "classification/" + cmd["id"]
    result = authority.receipt(name)
    if not result:  # An acknowledgement may have been lost after the canonical commit.
        before = authority.ref(LINE)
        with scratch("record-candidate-") as tmp:
            folder = Path(tmp)
            _materialize_candidates(authority, before, folder)
            writer_outputs.materialize(authority, before, finding_decisions.files(request), folder)
            updated = finding_decisions.apply(folder, request, review_candidates.decisions(folder),
                                              repo=authority.root, human=cmd["payload"]["human"])
            doc = review_candidates.encoded(folder, updated).encode()
            target = folder / review_candidates.DECISIONS
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(doc)
            files = {review_candidates.DECISIONS: doc, review_candidates.PAGE: review_candidates.render(folder).encode()}
            result = writer_outputs.publish(authority, services, name, before, files, "Record finding assessments")
    return {"revision": result["after"], "decisions": sorted(e["subject"] for e in request["edits"])}


def apply_decisions(services, authority, event):
    import review_candidates
    from factory.landing import writer_outputs

    with authority.ledger() as ledger:
        cmd = ledger.command(event["command"])
        if cmd["state"] == "completed":
            return cmd["answer"]
        if "confirmation" in cmd["payload"]:
            answer = _confirmed(services, authority, cmd)
            from publication_guard import protected
            import finding_disclosure
            guarded = protected(authority.root)
            with ledger.transaction():
                if guarded:
                    finding_disclosure.reconsider(ledger, event, cmd)
                ledger.answer(cmd["id"], "completed", answer)
            return answer
        before = authority.ref(LINE)
        with scratch("candidate-decisions-") as tmp:
            folder = Path(tmp)
            _materialize_candidates(authority, before, folder)
            decision_map = review_candidates.decisions(folder)
            for identity, update in cmd["payload"]["decisions"].items():
                actual = decision_map.get(identity)
                if actual != update["expected"] and actual != update["proposed"]:
                    raise WriterError(
                        "conflicting classification for "
                        + identity
                        + ". Both the existing row and command are retained"
                    )
                decision_map[identity] = update["proposed"]
            doc = review_candidates.encoded(folder, decision_map).encode()
            target = folder / review_candidates.DECISIONS
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(doc)
            files = {
                review_candidates.DECISIONS: doc,
                review_candidates.PAGE: review_candidates.render(folder).encode(),
            }
            result = writer_outputs.publish(
                authority, services, "classification/" + cmd["id"], before, files, "Classify review candidates"
            )
        answer = {"revision": result["after"], "decisions": sorted(cmd["payload"]["decisions"])}
        with ledger.transaction():
            ledger.answer(cmd["id"], "completed", answer)
        return answer


def site_record(authority, revision, tag=None):
    import promotion
    from factory.landing.commit_writer import full_sha

    revision = full_sha(revision)
    ref = "refs/tags/" + promotion.tag_name(revision)
    named = authority.ref(ref)
    if not named or tag and tag != named:
        raise WriterError("awaiting the observed promotion tag for " + revision)
    raw = authority.call("cat-file", "tag", named)
    headers, _, body = raw.partition(b"\n\n")
    record = promotion.read_receipt(body.decode())
    if not record or record.get("commit") != revision or b"object " + revision.encode() not in headers.splitlines():
        raise WriterError("the annotated promotion receipt does not cover the selected revision")
    return {
        "schema": "itl-public-site/v1",
        "revision": revision,
        "releaseTag": named,
        "tree": record["tree"],
        "test": record["test"],
        "evidence": record["held"],
        "inventory": record["inventory"],
    }


def visible_site(authority, revision=None):
    pointer = authority.directory / "view-generations/site/current.json"
    if revision is None and pointer.is_file():
        return json.loads(pointer.read_bytes())
    selected = revision or authority.ref("refs/remotes/origin/main") or authority.ref("refs/heads/main")
    if not selected:
        raise WriterError("no main ref or recorded site generation")
    return site_record(authority, selected)


def site(authority, event):
    import artifacts

    target = event["after"]
    folder = authority.directory / "view-generations/site"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    pointer = folder / "current.json"
    payload = {**site_record(authority, target, event["tag"]), "sourceEvent": event["id"]}
    artifacts.write_durably(folder / (target + ".json"), json.dumps(payload, sort_keys=True).encode(), replace=False)
    with authority.lock():
        prior = json.loads(pointer.read_bytes()) if pointer.is_file() else None
        if prior and not authority.ancestor(prior["revision"], target):
            return {"state": "superseded", "visible": prior["revision"]}
        artifacts.write_durably(pointer, json.dumps(payload, sort_keys=True).encode())
    return payload
