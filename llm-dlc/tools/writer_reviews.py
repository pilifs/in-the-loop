"""Durable receipt-to-review delivery using the project publisher's retained-input contract."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

import artifacts
from factory.landing.commit_writer import LINE, WriterError, key
import project_pr
import review_preparation as preparation
from factory.landing import review_history
import finding_confirmation
from factory.landing import change_log
from factory.landing import writer_effects
from factory.landing import writer_outputs
from factory.base.places import scratch
from factory.rules import review_inputs, reviews as review_rules
from factory.rules.review_inputs import HANDLER, brief_path, collect_inputs, read, selector_version  # noqa: F401  used by its callers


def register(authority, pair, view, *, revision=None):
    generation = authority.mode()
    revision = revision or authority.ref(LINE)
    home = authority.directory / "prepared-reviews"
    logical, aggregate, snap, payload = review_inputs.prepare_request(authority, revision, pair, view, home)
    repo = authority.baseline()["repository"]
    with authority.lock(), authority.ledger() as ledger:
        if authority.mode() != generation or generation["mode"] != "active" or authority.ref(LINE) != revision:
            raise WriterError("stale review inputs during registration")
        if old := ledger.command(logical):
            return old
        current = ledger.selected(aggregate)
        if current["command"]:
            prior = ledger.command(current["command"])["payload"]
            if prior["source"] != revision and not authority.ancestor(authority.current_revision(prior["source"]), revision):
                raise WriterError("a newer assessment already owns this review")
            if missing := review_inputs.lost(prior, snap):
                raise review_inputs.Refused("results-missing", *missing)
        return ledger.issue(
            repo, logical, "PrepareReview", aggregate, payload(), ["review"], expected=current["generation"]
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
    if name := review_inputs.outdated(authority, before, case, snap):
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
            advisory = finding_confirmation.handoff(json.loads(raw), manifest["case"])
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
    found = review_rules.ready(authority, revision, event)
    if "state" in found:
        return found
    cmd = register(authority, found["pair"], {"jobs": found["jobs"]}, revision=revision)
    return {"reviewCommand": cmd["id"], "source": cmd["payload"]["source"], "generation": cmd["generation"]}


def covers(authority, cmd, evidence, tip):
    """Match only a published generation containing this exact receipt or registration."""
    answer, payload = cmd["answer"] or {}, cmd["payload"]
    if (cmd["kind"] != "PrepareReview" or cmd["state"] != "completed"
            or evidence.get("kind") != "ReviewEvidenceAvailable"
            or evidence.get("aggregate") != cmd["aggregate"]
            or cmd["aggregate"] != "review/" + evidence.get("case", "")
            or not evidence.get("revision") or not payload.get("source")
            or not authority.ancestor(authority.current_revision(evidence["revision"]), authority.current_revision(payload["source"]))
            or not authority.ancestor(authority.current_revision(answer["revision"]), tip)):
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
        if "caller" in evidence and any(review_rules.caller_problem(authority, rev, evidence)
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
