"""Durable receipt-to-review delivery using the project publisher's retained-input contract."""

from __future__ import annotations

from dataclasses import dataclass
import fcntl
import hashlib
import json
from pathlib import Path
import re
import tempfile

import artifacts
from factory.landing.commit_writer import LINE, WriterError, key
import project_pr
import review_preparation as preparation
from factory.landing import review_history
import finding_confirmation
from factory.landing import change_log
from factory.landing import writer_effects
from factory.landing import writer_outputs
import writer_review_inputs
from factory.base.places import scratch


HANDLER = key(
    [
        hashlib.sha256((Path(__file__).resolve().parents[2] / name).read_bytes()).hexdigest()
        for name in ("llm-dlc/tools/project_review.py", "llm-dlc/tools/review_preparation.py", "llm-dlc/tools/project_observations.py",
                     "llm-dlc/tools/writer_reviews.py", "factory/landing/review_history.py", "factory/landing/change_log.py")
    ]
)
JOB = re.compile(r'"(\d{8}-\d{6}-[A-Za-z0-9._-]+)"')


def read(path):
    return json.loads(path.read_bytes())


def collect_inputs(authority, revision, pair, view, root, *, collected_at=None):
    from promotion_records import layout

    receipts_at = collected_at or revision
    case = project_pr.folder(pair)
    writer_outputs.materialize(authority, revision, [case], root)
    plan_path = root / case / "plan.json"
    if not plan_path.is_file():
        raise WriterError(f"awaiting canonical case {case} at {revision}")
    registered = read(root / case / "comparison.json")
    for field in ("entry", "url", "before", "after", "assessment", "routingSha256"):
        if pair.get(field) != registered.get(field):
            raise WriterError("review registration changed at " + field)
    plan = read(plan_path)
    launches = [r["launch"]["path"] for r in plan.get("firstEvidence", {}).get("rules", []) if r.get("launch")]
    writer_outputs.materialize(authority, revision, launches, root)
    inputs = [plan, registered, *preparation.qualification_inputs(root, plan)]
    if prior := preparation.runtime_paths(pair, plan):
        writer_outputs.materialize(authority, revision, prior, root)
        inputs.append(preparation.runtime_descriptor(root, pair, plan))
    if (root / case / "handoff.json").is_file():
        inputs.append(read(root / case / "handoff.json"))
    selected = plan.get("verificationBatch") or {"name": pair["entry"] + "-proof", "row": "review"}
    batch = Path("verification/batches") / (selected["name"] + ".json")
    references = set(preparation.input_paths(inputs))
    results = {p for p in references if p.is_relative_to("verification/results")}
    writer_outputs.materialize(authority, revision, [batch, *(references - results)], root)
    writer_outputs.materialize(authority, receipts_at, results, root)
    referenced = preparation.referenced_jobs(json.dumps(inputs))
    jobs = {row["id"] for row in view.get("jobs", []) if row["id"] in referenced}
    # Private staging and automatic intake have no complete queue view. Include each named collector
    # already present at the selected revision, independently of which delivery woke this review.
    for job in referenced - jobs:
        names = [layout.result_rel(job, shape) + "/result.json" for shape in ("flat", "shards")]
        if authority.call("--literal-pathspecs", "ls-tree", "-z", receipts_at, "--", *names):
            jobs.add(job)
    for rule in plan.get("firstEvidence",{}).get("rules",[]):
        jobs.add(rule["collector"]["job"])
        jobs.update(r["job"] for r in rule.get("nativeRechecks",{}).values())
        jobs.update(w["collector"]["job"] for w in rule.get("certificateDetails", {}).get("witnesses", []))
    if retained := plan.get("retainedAttempt"):
        jobs.add(retained["job"])
    if (root / batch).is_file():
        jobs.update(row["job"] for row in read(root / batch)["rows"].get(selected["row"], {}).get("history", []))
    jobs.update(row["id"] for row in view.get("jobs", []) if row.get("case") == pair["entry"])
    rows = {row["id"]: row for row in view.get("jobs", []) if row["id"] in jobs}
    for job in sorted(jobs):
        if not re.fullmatch(r"[A-Za-z0-9._-]+", job):
            raise WriterError("invalid registered proof job")
        names = [layout.result_rel(job, shape) for shape in ("flat", "shards")]
        writer_outputs.materialize(authority, receipts_at, names, root)
        found = [root / rel / "result.json" for rel in names if (root / rel / "result.json").is_file()]
        if len(found) > 1 and preparation.sha(found[0]) != preparation.sha(found[1]):
            raise WriterError("conflicting copies of collector receipt " + job)
        receipt = found[0] if found else None
        prior = rows.get(job, {"id": job, "state": "queued"})
        if receipt:
            result = read(receipt)
            if result.get("id") != job:
                raise WriterError("collector receipt identifies another job")
            claimed = (prior.get("result") or {}).get("receiptSha256")
            if claimed and claimed != preparation.sha(receipt):
                raise WriterError("collector receipt differs from the canonical result")
            rows[job] = {**prior, "state": "collected", "result": {"where": "collected", "status": result["status"]}}
            extra = [item["path"] for item in result.get("outputs", [])
                     if (Path(item["path"]) in references
                         or preparation.delivered_run_member(pair, plan, job, Path(item["path"])))
                     and not (root / item["path"]).exists()]
            writer_outputs.materialize(authority, receipts_at, extra, root)
        elif collected_at or prior.get("result"):
            raise WriterError("awaiting canonical collection of " + job)
    return {"jobs": list(rows.values())}


def brief_path(plan):
    """Only a repository brief explicitly identified by the pinned plan can join other cases."""
    path = plan.get("brief")
    if (isinstance(path, str) and re.fullmatch(r"llm-dlc/loops/[A-Za-z0-9_./-]+\.md", path)
            and ".." not in Path(path).parts and str(Path(path)) == path):
        return path
    return None


def selector_version(plan):
    """Do not reuse a writer command issued before the Boolean qualifier was available."""
    spec = (plan.get("route") or {}).get("formalAttempt")
    if not spec:
        return None
    import project_formal_predicate as predicate
    if not predicate.is_qualified_predicate(spec):
        return None
    return key(["qualified-formal/v1", HANDLER, predicate.project_first_evidence.IMPLEMENTATION,
                *(hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
                  for module in (predicate, predicate.native_selectors, predicate.jvmcontract_io))])


def register(authority, pair, view, *, revision=None):
    generation = authority.mode()
    revision = revision or authority.ref(LINE)
    case = project_pr.folder(pair)
    aggregate = "review/" + str(case)
    home = authority.directory / "prepared-reviews"
    home.mkdir(parents=True, mode=0o700, exist_ok=True)
    registration = authority.command("cat-file", "blob", f"{revision}:{case}/plan.json")
    plan = json.loads(registration.stdout) if not registration.returncode else {}
    retained_job = (plan.get("retainedAttempt") or {}).get("job")
    registered_jobs = set(JOB.findall(json.dumps(plan.get("firstEvidence",{}))))
    selected = [
        {k: row.get(k) for k in ("id", "state", "why", "result", "case")}
        for row in view.get("jobs", [])
        if row.get("case") == pair.get("entry") or row.get("id") == retained_job or row.get("id") in registered_jobs or row.get("id") in json.dumps(pair)
    ]
    address = key([revision, aggregate, selected])
    directory = home / address
    directory.mkdir(mode=0o700, exist_ok=True)
    with (directory / "intake.lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        frozen, source = directory / "input", directory / "source"
        if not (frozen / "input.json").is_file():
            source.mkdir(mode=0o700, exist_ok=True)
            selected_view = collect_inputs(authority, revision, pair, view, source)
            with tempfile.TemporaryDirectory(dir=directory) as tmp:
                staged = Path(tmp) / "input"
                preparation.freeze(source, pair, selected_view, staged)
                staged.rename(frozen)
                artifacts.fsync_dir(directory)
        snap = read(frozen / "input.json")
    basis = {
        k: snap.get(k)
        for k in (
            "assessment",
            "registration",
            "plan",
            "planRevision",
            "receipts",
            "externalInputs",
            "batchSha256",
            "selectedJobs",
        )
    }
    basis["jobs"] = [{k: r.get(k) for k in ("id", "state", "why")} for r in snap["view"]["jobs"]]
    basis["derivations"] = {
        p: sha
        for p, sha in snap["files"].items()
        if p.startswith(("derivations/", "public/adapter/")) or p.endswith("derivation.json")
    }
    if plan.get("firstEvidence") or plan.get("finiteDomains"):
        from project_first_evidence import IMPLEMENTATION
        basis["qualifierSha256"] = (plan.get("firstEvidence") or {}).get("implementationSha256", IMPLEMENTATION)
    if any("certificateDetails" in r for r in plan.get("firstEvidence", {}).get("rules", [])):
        import certificate_details
        basis["certificateDetailsSha256"] = certificate_details.IMPLEMENTATION
    if plan.get("route", {}).get("kind") == "lean-kernel":
        import project_lean
        basis["leanQualifierSha256"] = hashlib.sha256(Path(project_lean.__file__).read_bytes()).hexdigest()
    selector = selector_version(plan)
    if selector:
        basis["selectorQualifierSha256"] = selector
    logical = key([aggregate, basis])
    repo = authority.baseline()["repository"]
    with authority.lock(), authority.ledger() as ledger:
        if authority.mode() != generation or generation["mode"] != "active" or authority.ref(LINE) != revision:
            raise WriterError("stale review inputs during registration")
        if old := ledger.command(logical):
            return old
        current = ledger.selected(aggregate)
        if current["command"]:
            prior = ledger.command(current["command"])["payload"]
            if prior["source"] != revision and not authority.ancestor(prior["source"], revision):
                raise WriterError("a newer assessment already owns this review")
            if prior["plan"] == snap["plan"] and set(prior["receipts"]) - set(snap["receipts"]):
                missing = sorted(set(prior["receipts"]) - set(snap["receipts"]))
                raise WriterError("a previously collected receipt is missing from the proposed review: "
                                  + ", ".join(missing))
        payload = {
            "source": revision,
            "input": address,
            "digest": snap["inputSha256"],
            "plan": snap["plan"],
            "registration": snap["registration"],
            "receipts": sorted(snap["receipts"]),
            "handler": HANDLER,
            **({"selectorQualifierSha256": selector} if selector else {}),
            "brief": brief_path(plan),
        }
        return ledger.issue(
            repo, logical, "PrepareReview", aggregate, payload, ["review"], expected=current["generation"]
        )


def _recover_runtime(authority, revision, snap, plan, destination):
    """Reopen an old key-only command without changing its inputs or consulting the moving line."""
    from promotion_records import layout

    pair = snap["pair"]
    prior = preparation.runtime_paths(pair, plan)
    if not prior or str(prior[1]) in snap["externalInputs"]:
        return None
    writer_outputs.materialize(authority, revision, prior, destination)
    extra = preparation.runtime_descriptor(destination, pair, plan)
    if (preparation.sha(destination / prior[1]) != snap["files"].get("runtime-setup.json")
            or snap["externalInputs"].get(extra["receipt"]) != extra["sha256"]):
        raise WriterError("the original runtime is not bound to this frozen assessment")
    jobs = [layout.result_rel(extra["job"], shape) for shape in ("flat", "shards")]
    writer_outputs.materialize(authority, revision, [*jobs, extra["receipt"]], destination)
    receipts = [destination / job / "result.json" for job in jobs if (destination / job / "result.json").is_file()]
    expected = read(destination / prior[1]).get("jobReceiptSha256")
    if not receipts or any(preparation.sha(p) != expected for p in receipts):
        raise WriterError("resolver receipt differs from the frozen runtime projection")
    return destination


@dataclass
class Prepared:
    event: dict
    cmd: dict
    files: dict
    manifest: dict
    subject: str
    body: str


def _prepare(authority, ledger, event, before):
    cmd = ledger.command(event["command"])
    if cmd["state"] in ("completed", "cancelled"):
        return cmd["answer"]
    archive = authority.directory / "prepared-reviews" / cmd["payload"]["input"]
    publication = "review/" + cmd["id"]
    already = authority.receipt(publication)
    if already:
        identity = already["evidence"]["preparedManifest"]
        return accepted(ledger, authority, event, cmd, already, read(archive / ("manifest-" + identity + ".json")))
    if ledger.selected(cmd["aggregate"])["command"] != cmd["id"]:
        with authority.lock(), ledger.transaction():
            next_command = ledger.selected(cmd["aggregate"])["command"]
            if next_command == cmd["id"] or authority.receipt(publication):
                raise WriterError("stale review selection, reconcile the published receipt")
            detail = {"state": "superseded", "command": cmd["id"], "successor": next_command}
            return ledger.answer(cmd["id"], "cancelled", detail)["answer"]
    frozen = archive / "input"
    snap = read(frozen / "input.json")
    if snap["inputSha256"] != cmd["payload"]["digest"]:
        raise WriterError("frozen review inputs differ from the authorized command")
    case = project_pr.folder(snap["pair"])
    for name, expected in (("plan.json", snap["plan"]), ("comparison.json", snap["registration"])):
        raw = authority.call("cat-file", "blob", f"{before}:{case}/{name}")
        if expected and hashlib.sha256(raw).hexdigest() != expected:
            raise WriterError(f"stale assessment {name} at {before}")
    with scratch("writer-review-") as tmp:
        stage = Path(tmp) / "prepared"
        plan = read(frozen / "tree" / case / "plan.json")
        if cmd["payload"].get("brief") and brief_path(plan) != cmd["payload"]["brief"]:
            raise WriterError("frozen plan identifies a different brief")
        runtime = _recover_runtime(authority, cmd["payload"]["source"], snap, plan, Path(tmp) / "runtime")
        if Path(snap["root"]) != (archive / "source").resolve():
            # A restored frozen tree's source links belonged to another host. Recreate them solely
            # from the backed-up inputs, then verify the very same registered input identity.
            frozen = Path(tmp) / "relocated"
            preparation.freeze(archive / "source", snap["pair"], snap["view"], frozen,
                               legacy_runtime=runtime is not None)
            if read(frozen / "input.json")["inputSha256"] != snap["inputSha256"]:
                raise WriterError("restored proof inputs differ from the authorized review")
        options = {"runtime_root": runtime} if runtime is not None else {}
        selector = selector_version(plan)
        if selector != cmd["payload"].get("selectorQualifierSha256"):
            raise WriterError("selector implementation changed. Register a fresh review for this plan")
        if selector or plan.get("firstEvidence") or plan.get("finiteDomains") or plan.get("route", {}).get("kind") == "lean-kernel":
            options["repository"] = authority.root
        review, manifest = preparation.prepare(frozen, stage, **options)
        if selector and any(isinstance(side, dict) and side.get("kind") == "qualified-formal"
                            and side.get("conclusion") == "open"
                            for claim in review["claims"] for side in claim["sides"].values()):
            raise WriterError("the review handler did not qualify the registered selector batch")
        files = {}
        for name, sha in manifest["files"].items():
            path = stage / case / name
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != sha:
                raise WriterError("prepared file changed before visibility")
            files[str(case / name)] = data

        if review.get("evidenceKind") == "lean-kernel/v1":
            # A validated model can be reopened while this generation's application is pending.
            import immutable
            for attempt in review["attempts"]:
                ref = attempt.get("receipts", {}).get("model")
                if ref:
                    raw = files.get(str(case / ref["path"]))
                    if raw is None:
                        raw = (stage / case / ref["path"]).read_bytes()
                    if immutable.digest(raw) != ref["sha256"]:
                        raise WriterError("validated model differs before durable registration")
                    immutable.publish(authority.directory / "proof-receipts" / "models" / (ref["sha256"] + ".json"), raw)

        path = str(case / "review.json")
        prior_raw = change_log.blob(authority.call, before, path)
        previous = json.loads(prior_raw) if prior_raw is not None else None
        attestation = {**manifest, "handler": HANDLER, "case": case.as_posix()}
        notes = change_log.reviews(authority.call, before, cmd["payload"]["source"], {path: files[path]})
        if notes:
            files.update(notes)
            attestation["changes"] = {p: change_log.digest(raw) for p, raw in notes.items()}
        identity = key(attestation)
        artifacts.write_durably(
            archive / ("manifest-" + identity + ".json"),
            json.dumps(attestation, sort_keys=True).encode(),
            replace=False,
        )
        body = "Review " + path + ("\n" + "\n".join(sorted(notes)) if notes else "")
        return Prepared(event, cmd, files, attestation, review_history.subject(review, previous), body)


def _publish(services, authority, ledger, before, ready):
    def fence(_):
        if any(ledger.selected(row.cmd["aggregate"])["command"] != row.cmd["id"] for row in ready):
            return "stale review generation during publication"

    first, because = ready[0], {row.cmd["payload"]["source"] for row in ready}
    if len(ready) == 1:
        return writer_outputs.publish(
            authority, services, "review/" + first.cmd["id"], before, first.files,
            first.subject + "\n\n" + first.body, fence=fence, manifest=key(first.manifest), because=because)

    brief = first.cmd["payload"].get("brief")
    files, reviews = {}, {}
    for row in ready:
        if not brief or row.cmd["payload"].get("brief") != brief:
            raise WriterError("cannot combine reviews from different briefs")
        if files.keys() & row.files.keys():
            raise WriterError("overlapping prepared review outputs")
        files.update(row.files)
        reviews["review/" + row.cmd["id"]] = key(row.manifest)
    message = f"Publish {len(ready)} reviews for {Path(brief).stem}\n\n" + brief + "\n\n" + "\n\n".join(
        row.subject + "\n" + row.body for row in ready)
    return writer_outputs.publish(
        authority, services, "review-batch/" + key(sorted(reviews)), before, files, message,
        fence=fence, reviews=reviews, because=because)


def apply_batch(services, authority, events):
    """Prepare independently, admit once, then acknowledge each command against its own attestation."""
    answers, ready = {}, []
    before = authority.ref(LINE)
    with authority.ledger() as ledger:
        for event in events:
            try:
                row = _prepare(authority, ledger, event, before)
                if isinstance(row, Prepared):
                    ready.append(row)
                else:
                    answers[event["id"]] = row
            except Exception as exc:
                answers[event["id"]] = exc
        if not ready:
            return answers
        try:
            _publish(services, authority, ledger, before, ready)
        except Exception as exc:
            answers.update((row.event["id"], exc) for row in ready)
            return answers
        for row in ready:
            # Use the permanent lookup even here. A concurrent publisher may
            # have won the same submission with a different parent.
            try:
                receipt = authority.receipt("review/" + row.cmd["id"])
                if not receipt:
                    raise WriterError("missing accepted receipt for review/" + row.cmd["id"])
                identity = receipt["evidence"]["preparedManifest"]
                manifest = row.manifest
                if key(manifest) != identity:
                    archive = authority.directory / "prepared-reviews" / row.cmd["payload"]["input"]
                    manifest = read(archive / ("manifest-" + identity + ".json"))
                answers[row.event["id"]] = accepted(ledger, authority, row.event, row.cmd, receipt, manifest)
            except Exception as exc:
                answers[row.event["id"]] = exc
    return answers


def apply(services, authority, event):
    result = apply_batch(services, authority, [event])[event["id"]]
    if isinstance(result, Exception):
        raise result
    return result


def accepted(ledger, authority, event, cmd, receipt, manifest):
    if (key(manifest) != receipt["evidence"]["preparedManifest"]
            or cmd["aggregate"] != "review/" + manifest["case"]
            or cmd["payload"]["digest"] != manifest["inputSha256"]):
        raise WriterError("the prepared manifest differs from its accepted receipt")
    advisory = {}
    for name, sha in manifest["files"].items():
        raw = authority.call("cat-file", "blob", f"{receipt['after']}:{manifest['case']}/{name}")
        if hashlib.sha256(raw).hexdigest() != sha:
            raise WriterError("the published generation differs from its frozen manifest")
        if name == "review.json":
            advisory = finding_confirmation.handoff(json.loads(raw))
    for path, sha in manifest.get("changes", {}).items():
        raw = change_log.blob(authority.call, receipt["after"], path)
        if raw is None or change_log.digest(raw) != sha:
            raise WriterError("the published change note differs from its frozen manifest")
    fields = {
        **advisory,
        **({"changes": manifest["changes"]} if "changes" in manifest else {}),
        "revision": receipt["after"],
        "submission": receipt["submission"],
        "input": manifest["inputSha256"],
        "registration": manifest["registration"],
        "receipts": manifest["receipts"],
        "files": manifest["files"],
        "handler": manifest["handler"],
        "generation": cmd["generation"],
    }
    from publication_guard import protected
    consumers = ["disclosure"] if protected(authority.root) else []
    with ledger.transaction():
        ledger.fact(event["repository"], "ViewPublished", cmd["aggregate"], cmd["id"], fields, consumers)
        ledger.answer(cmd["id"], "completed", fields)
    return fields


def intake(authority, event):
    revision = authority.ref(LINE)
    case = event["case"]
    if not case.startswith("verification/projects/") or ".." in Path(case).parts:
        raise WriterError("unexpected case path in collected evidence")
    found = writer_review_inputs.classify(authority, revision, case)
    if found["kind"] in ("ambiguous", "support"):
        # Historical caller triggers require explicit reconciliation. Never repurpose a receipt.
        return {"state": "waiting", "reason": found.get("reason", "supporting caller needs disposition"),
                "member": "comparison.json", "revision": revision}
    missing = ("comparison.json" if found["kind"] == "missing" else
               "plan.json" if not authority.call("--literal-pathspecs", "ls-tree", "-z", revision,
                                                  "--", case + "/plan.json") else None)
    if missing:
        return {"state": "waiting", "reason": "awaiting canonical case " + case,
                "member": missing, "revision": revision}
    if reason := writer_review_inputs.caller_problem(authority, revision, event):
        return {"state": "waiting", "reason": reason, "member": "comparison.json", "revision": revision}
    pair = found["pair"]
    jobs = (
        [
            {
                "id": event["job"],
                "case": pair["entry"],
                "state": "collected",
                "result": {"where": "collected", "receiptSha256": event["receipt"]},
            }
        ]
        if event.get("job")
        else []
    )
    cmd = register(authority, pair, {"jobs": jobs}, revision=revision)
    return {"reviewCommand": cmd["id"], "source": cmd["payload"]["source"], "generation": cmd["generation"]}


def covers(authority, cmd, evidence, tip):
    """Match only a published generation containing this exact receipt or registration."""
    answer, payload = cmd["answer"] or {}, cmd["payload"]
    if (cmd["kind"] != "PrepareReview" or cmd["state"] != "completed"
            or evidence.get("kind") != "ReviewEvidenceAvailable"
            or evidence.get("aggregate") != cmd["aggregate"]
            or cmd["aggregate"] != "review/" + evidence.get("case", "")
            or not evidence.get("revision") or not payload.get("source")
            or not authority.ancestor(evidence["revision"], payload["source"])
            or not authority.ancestor(answer["revision"], tip)):
        return False
    published = authority.receipt("review/" + cmd["id"])
    if not published or published["after"] != answer["revision"]:
        return False
    visible = authority.command("cat-file", "blob", f"{tip}:{evidence['case']}/review.json")
    if visible.returncode or hashlib.sha256(visible.stdout).hexdigest() != answer["files"].get("review.json"):
        return False
    if job := evidence.get("job"):
        if not evidence.get("receipt") or answer["receipts"].get(job, {}).get("receipt") != evidence["receipt"]:
            return False
        if "caller" in evidence and any(writer_review_inputs.caller_problem(authority, rev, evidence)
                                        for rev in {payload["source"], tip}):
            return False
    for revision in {tip} if evidence.get("job") else {tip, evidence["revision"]}:
        for name, field in (("comparison.json", "registration"), ("plan.json", "plan")):
            raw = authority.command("cat-file", "blob", f"{revision}:{evidence['case']}/{name}")
            if raw.returncode or hashlib.sha256(raw.stdout).hexdigest() != payload.get(field):
                return False
    return True


def cover_intake(authority, ledger, cmd):
    with authority.lock(), ledger.transaction():
        if ledger.selected(cmd["aggregate"])["command"] != cmd["id"]:
            return
        tip = authority.ref(LINE)
        rows = ledger.db.execute(
            """SELECT e.payload FROM deliveries d JOIN events e ON d.event=e.id
            WHERE d.consumer='review-intake' AND d.state IN ('pending','waiting','retry','blocked')
            AND json_extract(e.payload,'$.aggregate')=?""", (cmd["aggregate"],)
        ).fetchall()
        for row in rows:
            evidence = json.loads(row[0])
            if covers(authority, cmd, evidence, tip):
                ledger.cover(evidence["id"], "review-intake", {"state": "covered", "reviewCommand": cmd["id"],
                                                               "revision": cmd["answer"]["revision"]})


def publish(services, authority, pair, view):
    cmd = register(authority, pair, view)
    event = key([authority.baseline()["repository"], "PrepareReview", cmd["id"]])
    with authority.ledger() as ledger:
        ledger.retry(event, "review")
    result = writer_effects.work(authority, "review", lambda e: apply(services, authority, e), event=event)
    with authority.ledger() as ledger:
        observed = ledger.command(cmd["id"])
        if observed["state"] == "completed":
            cover_intake(authority, ledger, observed)
    if observed["state"] != "completed":
        raise project_pr.Problem(f"review delivery {cmd['id']} is pending: {result}")
    target = f"{observed['answer']['revision']}:{project_pr.folder(pair)}/review.json"
    return json.loads(authority.call("cat-file", "blob", target))
