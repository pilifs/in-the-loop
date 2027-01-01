"""Select independent projection work from the paths and collector records of a landed revision."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from factory.landing.commit_writer import LINE, WriterError, key
from factory.base.places import scratch
from factory.rules.landings import ENGINE_COST_INPUT, SESSION_INPUT, SHARED_INPUTS, wanted


METRICS_WINDOW = 30 * 60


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

    # Only a successful listing can show the page is absent. A read failure must leave numbering due.
    if not authority.call("ls-tree", "-z", revision, "--", finding_numbers.PAGE):
        return None
    # Search the pinned tree, including stale citations outside the findings page.
    excluded = [":!" + prefix.rstrip("/") for prefix in finding_numbers.KEPT]
    found = authority.command("grep", "-IlzF", *finding_numbers.GREP_PATTERNS, revision, "--", ".", *excluded)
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
    """All paths of a commit, and those that are ordinary files. Only a listing that worked can show that one is absent. After a failed
    read the page stays due."""
    tracked_entries, regular_paths = [], set()
    for row in filter(None, authority.call("ls-tree", "-r", "-z", revision).split(b"\0")):
        meta, raw = row.split(b"\t", 1)
        mode, kind, _oid = meta.decode().split()
        path = raw.decode()
        tracked_entries.append(path + ("\0x" if mode == "100755" else ""))
        if mode in ("100644", "100755") and kind == "blob":
            regular_paths.add(path)
    return tracked_entries, regular_paths


def _script_patterns(bases):
    # One POSIX ERE keeps grep -o's leftmost, then longest match across all
    # names. Escape only operators outside bracket expressions and intervals.
    escapes = str.maketrans({c: "\\" + c for c in r"\.^$|?*+()[{"})
    pattern = "|".join(base.translate(escapes) for base in bases)
    # Git splits -e at newlines. Keep the old arguments in that case, and
    # before a combined argument could hit the OS per-argument size limit.
    if "\n" in pattern or len(os.fsencode(pattern)) >= 64 * 1024:
        return ["-F", "-z", *(arg for base in bases for arg in ("-e", base))]
    return ["-E", "-z", "-e", pattern]


def script_outputs(authority, revision, folder):
    from factory.landing import writer_outputs

    tracked_entries, regular_paths = _tree_entries(authority, revision)
    if "jobs/script_inventory.py" not in regular_paths:
        return None
    jobs_dir = str(Path(__file__).resolve().parents[2] / "jobs")
    if jobs_dir not in sys.path:
        sys.path.insert(0, jobs_dir)
    import script_inventory

    names = script_inventory.scripts(tracked_entries)
    bases = sorted({Path(name).name for name in names})
    page_hits = {}
    if bases:
        cmd = [
            "grep", "-o", "-I", *_script_patterns(bases),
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


def test_cost_input(path: str) -> bool:
    """Select from regular Git blobs, identically for publication and private comparisons."""
    if path in ("lib/Cargo.toml", "lib/tests/costs.json") or path.startswith("verification/test-costs/"):
        return True
    if (path.startswith(("lib/src/", "lib/tests/")) and path.endswith(".rs")) or ENGINE_COST_INPUT.fullmatch(path):
        return True
    if not path.endswith(".py") or path.startswith(("verification/jobs/", "verification/results/", "llm-dlc/traces/")):
        return False
    parts = path.split("/")
    return not (parts[0] == "examples" and len(parts) > 2 and parts[1][:1].isdigit())


def test_costs_outputs(authority, revision, folder):
    from factory.landing import writer_outputs

    _, regular_paths = _tree_entries(authority, revision)
    if not {"verification/test-costs/baseline.json.gz", "lib/tools/test_costs.py"} <= regular_paths:
        return None
    needed = [path for path in regular_paths if test_cost_input(path)]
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


def _submission(name, requested, before, digests):
    return "projection/" + key([name, requested, before, digests])


def _rendered_costs(authority, ledger, repository, before):
    """A previous render can cover this exact input, even if its request arrived late."""
    row = ledger.db.execute("""SELECT e.payload FROM views v JOIN events e ON e.seq=v.seq
        WHERE v.aggregate='projection/test-costs' AND e.kind='ViewPublished'""").fetchone()
    if not row:
        return False
    prior = json.loads(row[0])
    if (prior.get("repository") != repository or prior.get("input") != before or prior.get("revision") != before
            or prior.get("handler") != "test-costs" or not prior.get("requested")
            or "lib/tests/costs.json" not in (prior.get("files") or {})):
        return False
    # The view only locates a possible publication. Confirm the exact input
    # and output with the writer. A new line always gets a fresh estimate.
    submission = _submission("test-costs", prior["requested"], before, prior["files"])
    receipt = authority.receipt(submission) if prior.get("cause") == submission else None
    return bool(receipt and receipt["before"] == receipt["after"] == before and receipt["state"] == "satisfied")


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
    if prior:
        since = authority.current_revision(since)
    if prior and authority.ancestor(original, since):
        return {"state": "covered", "revision": since}
    return {"sessions": metric_sessions(authority.changes(since, before))}


PAGES = "metrics-pages"    # its row in the ledger's `progress`


def _checked_before(ledger):
    """The state of the writer's page check at the last render that was published, and the state and input of one that was refused since."""
    row = ledger.db.execute("SELECT value FROM progress WHERE name=?", (PAGES,)).fetchone()
    return json.loads(row[0]) if row else (None, None)


def _note_check(ledger, published, refused=None):
    ledger.db.execute("INSERT OR REPLACE INTO progress VALUES (?,?)", (PAGES, json.dumps([published, refused])))


def _leave_behind(files, refused):
    """Take each page that the writer would refuse out of FILES. It keeps its version on the line, and the others can go out."""
    behind = [path for path, data in files.items() if refused and refused(data, path)]
    for path in behind:
        del files[path]
    if behind:
        print(f"writer: {len(behind)} generated page(s) keep their earlier version", file=sys.stderr)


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
        if not after or not authority.ancestor(authority.current_revision(after), before):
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


def render(services, authority, event, acts=lambda: True):
    from factory.landing import writer_outputs
    from factory.landing.writer_commit import preparation

    name, original = event["handler"], event["revision"]
    source = authority.replacements().get(original, original)
    if not authority.ancestor(source, authority.ref(LINE)):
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
            (refused, state), (earlier, stuck) = authority.page_check(), _checked_before(ledger)
            # With another state each page may get back what was left out, or lose it. So it isn't covered, whatever the request.
            scope = metric_scope(authority, ledger, source, before) if earlier in (None, state) else {"sessions": None}
            if scope.get("state") == "covered":
                return scope
            if stuck == [state, before]:
                raise WriterError("awaiting another line: these pages were refused, and the same input would give them again")
            if waiting := _awaiting_private_transfer(services, authority, ledger, before, scope["sessions"], dependency=True):
                upstream, cut = waiting
                error = WriterError("waiting for private-transfer for " + cut)
                error.upstream_event = upstream
                raise error
            # The command imports moved modules through the old names. Keep their implementations in this copy too.
            sparse = ("llm-dlc", "jobs", "factory", "build", "planning/briefs", "planning/intake", "lib/tools",
                      "projects/java-proof-workflow/workloads", "verification/layout.py")
        if name == "finding-numbers":
            with scratch("writer-findings-") as tmp:
                files = finding_outputs(authority, before, Path(tmp))
            if files is None:
                return {"state": "not-applicable", "revision": before}
            if files and not acts():
                raise WriterError("awaiting itl, which writes these numbers")
        elif name == "candidate-page":
            with scratch("writer-candidates-") as tmp:
                files = candidate_outputs(authority, before, Path(tmp))
        elif name == "script-inventory":
            with scratch("writer-scripts-") as tmp:
                files = script_outputs(authority, before, Path(tmp))
            if files is None:
                return {"state": "not-applicable", "revision": before}
        elif name == "test-costs":
            if _rendered_costs(authority, ledger, event["repository"], before):
                return {"state": "covered", "revision": before}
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
                _leave_behind(files, refused)
        else:
            raise WriterError("unknown projection " + name)
        digests = {p: hashlib.sha256(v).hexdigest() for p, v in files.items()}
        submission = _submission(name, original, before, digests)
        try:
            result = writer_outputs.publish(
                authority, services, submission, before, files, "Render " + name.replace("-", " "), projection=name,
                because={original},
            )
        except WriterError as exc:
            if name == "metrics" and "candidate refused: " in str(exc):
                with ledger.transaction():
                    _note_check(ledger, earlier, [state, before])
            raise
        payload = {
            "revision": result["after"],
            "input": before,
            "requested": original,
            "handler": name,
            "files": digests,
        }
        covered = []
        if name == "metrics":
            # Include only unclaimed requests whose inputs this exact render contains.
            # Scheduling may have continued while rendering. Keep Git reads outside SQLite writes.
            pending = ledger.db.execute("""SELECT d.event,json_extract(e.payload,'$.revision')
                FROM deliveries d JOIN events e ON e.id=d.event
                WHERE d.consumer='metrics' AND d.state='pending' AND d.tries=0""").fetchall()
            mapping = authority.replacements()
            covered = [identity for identity, revision in pending if authority.ancestor(mapping.get(revision, revision), before)]
        with ledger.transaction():
            ledger.fact(event["repository"], "ViewPublished", "projection/" + name, submission, payload)
            if name == "metrics":
                _note_check(ledger, state)
            for identity in covered:
                ledger.cover(identity, name, {"state": "covered", "revision": before})
        return payload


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
    """Record the assessments or the filing choice that a request asks for, once."""
    import finding_disclosure
    from publication_guard import protected

    with authority.ledger() as ledger:
        cmd = ledger.command(event["command"])
        if cmd["state"] == "completed":
            return cmd["answer"]
        answer = _confirmed(services, authority, cmd)
        guarded = protected(authority.root)
        with ledger.transaction():
            if guarded:
                finding_disclosure.reconsider(ledger, event, cmd)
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
