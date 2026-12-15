"""Freeze a normal release request and execute independent, fenced publication deliveries."""

from __future__ import annotations

import contextlib
from dataclasses import replace
import fcntl
import hashlib
import json
import time

import artifacts
import checkpoint
from commit_writer import LINE, WriterError, key
import promotion
import writer_effects


def destination(session, digest):
    return key(["trace-cdn", session, digest])


@contextlib.contextmanager
def destination_lock(session, digest):
    folder = artifacts.home() / "publication-fences"
    folder.mkdir(parents=True, mode=0o700, exist_ok=True)
    # A correction can acquire its successor name during redaction. One session lock also fences that name.
    with (folder / (key(["trace-cdn", session]) + ".lock")).open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def record_request(s, authority, state, inventory, folder, skipped):
    repo = authority.baseline()["repository"]
    old, new = state["base"], state["commit"]
    logical = key([repo, "RequestPromotion", old, new])
    from publication_guard.gates import public_target
    if not public_target(authority.root, new, promotion=True) and not authority.ancestor(new, authority.ref(LINE)):
        raise WriterError("the selected revision is outside the admitted canonical history")
    if problems := s.decisions.decision_problems(new):
        raise WriterError("the selected revision has unresolved decision provenance")
    marks = promotion.withheld_here(s, inventory, promotion.promotion_records.WorkspaceLogs(s))
    if marks:
        promotion.record_withheld(s, state, marks)
        inventory = promotion.inventory(s, old, new, archive=False, test=None)
    cuts = [
        {"session": row["session"], "digest": row["digest"].removeprefix("sha256:"), "kind": row["kind"]}
        for row in inventory["members"]["traces"]
        if row["disposition"] == "pending" and (row.get("evidence") or {}).get("state") != "unpublished"
    ]
    # The complete frozen selection is stable on retry even after an individual transfer changes disposition.
    with authority.ledger() as ledger:
        if prior := ledger.command(logical):
            return prior
        children = []
        for cut in cuts:
            identity = key([logical, "public-transfer", cut["session"], cut["digest"]])
            event = {
                "schema": "itl-writer-event/v1",
                "repository": repo,
                "id": identity,
                "command": logical,
                "kind": "PublicTransferRequested",
                "aggregate": destination(cut["session"], cut["digest"]),
                "session": cut["session"],
                "digest": cut["digest"],
                "kindOfCut": cut["kind"],
            }
            children.append((event, ["public-transfer"]))
        payload = {
            "base": old,
            "target": new,
            "tree": state["tree"],
            "promotion": state["id"],
            "skip": skipped,
            "cuts": cuts,
            "transfers": [e["id"] for e, _ in children],
            "inventory": key([[r["session"], r["digest"], r["kind"]] for r in inventory["members"]["traces"]]),
            "authorizedBy": "promotion-request",
        }
        return ledger.issue(
            repo,
            logical,
            "RequestPromotion",
            "remote/origin/main",
            payload,
            ["promotion-finalize"],
            select=False,
            extra_events=children,
        )


def fenced(s, sid, sha):
    return (sid, sha) in s.traces.withdrawn_logs() or (
        artifacts.home() / "publication-fences" / (destination(sid, sha) + ".withdrawn")
    ).exists()


def mark_withdrawal(sid, sha, occurrence):
    target = artifacts.home() / "publication-fences" / (destination(sid, sha) + ".withdrawn")
    if not target.exists():
        artifacts.write_durably(
            target,
            json.dumps(
                {
                    "session": sid,
                    "sha256": sha,
                    "occurrence": occurrence,
                    "disposition": "withdrawn" if occurrence else "unpublished",
                    "readback": "pending",
                }
            ).encode(),
            replace=False,
        )


def retract(s, sid, sha, representations=()):
    names = sorted({sha, *representations})
    target = artifacts.home() / "publication-fences" / (destination(sid, sha) + ".withdrawn")
    marker = json.loads(target.read_bytes()) if target.is_file() else {}
    for name in names:
        mark_withdrawal(sid, name, marker.get("occurrence"))
    for name in names:
        url = s.traces.log_url(sid, name)
        s.traces.delete_log(sid, name)
        s.traces.purge_url(url)
        if s.traces.served(url, name) != "absent":
            raise WriterError("withdrawal awaits serving-boundary readback")
    for name in names:
        target = artifacts.home() / "publication-fences" / (destination(sid, name) + ".withdrawn")
        doc = json.loads(target.read_bytes())
        artifacts.write_durably(target, json.dumps({**doc, "representations": names, "readback": "absent"}).encode())


def publish(s, authority, event):
    sid, sha = event["session"], event["digest"]
    with authority.ledger() as ledger:
        command = ledger.command(event["command"])
        if not command or command["kind"] != "RequestPromotion" or event["id"] not in command["payload"]["transfers"]:
            raise WriterError("no frozen promotion authorizes this public transfer")
        req = command["payload"]
        state = {"id": req["promotion"], "base": req["base"], "commit": req["target"]}
        folder = promotion.releases(s) / state["id"]
        with destination_lock(sid, sha):
            if fenced(s, sid, sha):
                raise WriterError("public transfer superseded by withdrawal")
            remote = promotion.observed(s, promotion.tag_name(req["target"]))
            if remote["main"] != req["base"] and remote["tag_commit"] != req["target"]:
                raise WriterError("remote main moved beyond the authorized selection")
            if remote["develop"] is None or not authority.ancestor(req["target"], remote["develop"]):
                raise WriterError("the authorized revision is no longer on remote develop")
            if authority.mode()["mode"] != "active":
                raise WriterError("publication is paused at the cutover barrier")
            if s.traces.served(s.traces.log_url(sid, sha), sha) == "mismatch":
                raise WriterError("integrity failure at the immutable public content address")
            from capture_store import CaptureStore

            capture = CaptureStore()
            prior = promotion.published_urls(s)
            corrected = None if (sid, sha) in prior else capture.rendition(sid, sha, s.state.Redactor(at=req["target"]))
            selected = corrected["sha256"] if corrected else sha
            if corrected:
                current = authority.ref(LINE)
                if current != req["target"]:
                    applicable = capture.rendition(sid, sha, s.state.Redactor(at=current))
                    if not applicable or applicable["sha256"] != selected:
                        raise WriterError("a later policy selection superseded this rendition")
                if fenced(s, sid, selected):
                    raise WriterError("successor rendition was withdrawn")
                if s.traces.served(s.traces.log_url(sid, selected), selected) == "mismatch":
                    raise WriterError("integrity failure at the immutable successor content address")
                with contextlib.closing(artifacts.Archive()) as archive:
                    capture.assemble(sid, selected, corrected["cutId"], archive)
            row = {"session": sid, "digest": "sha256:" + selected, "kind": event["kindOfCut"], "disposition": "pending"}
            try:
                work = promotion.publish_pending(s, state, {"members": {"traces": [row]}}, folder)
            except Exception:
                if fenced(s, sid, sha):
                    successor = promotion.resealed(s).get((sid, sha), selected)
                    retract(s, sid, sha, (selected, successor))
                raise
            represented = promotion.resealed(s).get((sid, selected), selected)
            url = s.traces.log_url(sid, represented)
            if fenced(s, sid, sha) or fenced(s, sid, represented):
                retract(s, sid, sha, (represented,))
                raise WriterError("withdrawal won during public transfer")
            plain = s.traces.fetch_log(url)
            if hashlib.sha256(plain).hexdigest() != represented:
                raise WriterError("served representation failed its digest readback")
            if corrected and represented != selected:
                raise WriterError("uploader readback differs from the qualified successor")
            if corrected and promotion.resealed(s).get((sid, sha)) != represented:
                mapped = promotion.record_publication(
                    s,
                    sid,
                    sha,
                    "resealed",
                    **{"as": "sha256:" + represented},
                    by="release " + req["promotion"],
                    cut=corrected["cutId"],
                )
                promotion.seal_publications(s, [mapped])
            fields = {
                "named": sha,
                "session": sid,
                "sha256": represented,
                "bytes": len(plain),
                "url": url,
                "revision": req["target"],
                "readback": "verified",
            }
            if corrected:
                fields.update(cutId=corrected["cutId"], locallyAvailableAt=corrected["availableAt"])
            with ledger.transaction():
                aggregate = destination(sid, sha)
                identity = key([event["repository"], "TracePublished", aggregate, event["id"]])
                prior = ledger.lookup(event=identity)
                if prior:
                    if any(prior[0].get(k) != value for k, value in fields.items()):
                        raise WriterError("readback no longer matches the original authorized publication receipt")
                    observed_at = prior[0].get("verifiedAt")
                else:
                    observed_at = time.time()
                    ledger.fact(
                        event["repository"],
                        "TracePublished",
                        aggregate,
                        event["id"],
                        {**fields, "verifiedAt": observed_at},
                    )
            return {**fields, "newPublications": work["published"], "verifiedAt": observed_at}


def finalize(s, authority, event):
    from promotion_records import Blocked

    with authority.ledger() as ledger:
        cmd = ledger.command(event["command"])
        if cmd["state"] == "completed":
            return cmd["answer"]
        req = cmd["payload"]
        for child in req["transfers"]:
            if not any(row["state"] == "done" for row in ledger.status(child)):
                raise WriterError("awaiting public transfer " + child)

        def closed(state, doc, folder):
            if any(row["disposition"] == "pending" for row in doc["members"]["traces"]):
                raise Blocked("a trace in the frozen range still needs its authorized disposition")
            return {"to_publish": 0, "published": 0, "scans": 0, "from": {}}

        bound = replace(s, operations=replace(s.operations, publish_pending_logs=closed))
        code = promotion._release(bound, req["target"], False, req["skip"], expected_base=req["base"])
        if code:
            record = promotion._load(promotion.state_path(s, req["base"], req["target"])) or {}
            raise WriterError((record.get("last_failure") or {}).get("reason") or "the promotion gate has not cleared")
        remote = promotion.observed(s, promotion.tag_name(req["target"]))
        if remote["tag_commit"] != req["target"] or not authority.ancestor(req["target"], remote["main"]):
            raise WriterError("the remote has not acknowledged main and its matching promotion tag")
        fields = {
            "before": req["base"],
            "after": req["target"],
            "tag": remote["tag"],
            "tagTarget": remote["tag_commit"],
        }
        with ledger.transaction():
            fact = ledger.fact(event["repository"], "MainAdvanced", "remote/origin/main", cmd["id"], fields, ["site"])
            ledger.answer(cmd["id"], "completed", fact)
        return fact


def release(s, authority, revision, skipped, queue_only):
    if not s.state.person_at_terminal() and s.state.in_agent_session() and not s.traces.rehearsal_state():
        raise WriterError("a promotion request needs the operator's selection")
    made = []
    code = promotion._release(
        s,
        revision,
        False,
        skipped,
        request=lambda state, doc, folder: made.append(record_request(s, authority, state, doc, folder, skipped)),
    )
    if code or not made:
        return code
    cmd = made[0]
    print(json.dumps({"promotionRequest": cmd["id"], "state": cmd["state"], "target": cmd["payload"]["target"]}))
    if queue_only or cmd["state"] == "completed":
        return 0
    pairs = [(e, "public-transfer", publish) for e in cmd["payload"]["transfers"]]
    pairs.append(
        (key([authority.baseline()["repository"], "RequestPromotion", cmd["id"]]), "promotion-finalize", finalize)
    )
    for identity, consumer, handle in pairs:
        with authority.ledger() as ledger:
            ledger.retry(identity, consumer)
        receipts = writer_effects.work(
            authority, consumer, lambda e: handle(s, authority, e), event=identity, lease_seconds=3600
        )
        if any(row["state"] != "done" for row in receipts):
            print(json.dumps(receipts))
            return 1
    with authority.ledger() as ledger:
        return 0 if ledger.command(cmd["id"])["state"] == "completed" else 1


def request_checkpoint(s, authority, revision, queue_only):
    from publication_guard.gates import selected
    projection = selected(s, revision)
    target = projection or checkpoint.resolve(s, revision)
    if target["conflict"] or not projection and not authority.ancestor(target["commit"], authority.ref(LINE)):
        raise WriterError("checkpoint selection must be a conflict-free admitted revision")
    head, before = target["commit"], checkpoint.remote_ref(s, "develop")
    if not before:
        raise WriterError("the remote needs its initial develop checkpoint")
    if before == head:
        print(json.dumps({"state": "already-present", "commit": head}))
        return 0
    repo = authority.baseline()["repository"]
    identity = key([repo, "RequestCheckpoint", before, head])
    with authority.ledger() as ledger:
        cmd = ledger.issue(
            repo,
            identity,
            "RequestCheckpoint",
            "remote/origin/develop",
            {"before": before, "target": head},
            ["checkpoint"],
            select=False,
        )
    if queue_only:
        print(json.dumps({"checkpointRequest": identity, "state": cmd["state"], "target": head}))
        return 0
    event_id = key([repo, "RequestCheckpoint", identity])
    with authority.ledger() as ledger:
        ledger.retry(event_id, "checkpoint")
    writer_effects.work(authority, "checkpoint", lambda e: checkpoint_effect(s, authority, e), event=event_id)
    with authority.ledger() as ledger:
        outcome = ledger.command(identity)
        print(json.dumps(outcome["answer"] or {"checkpointRequest": identity, "deliveries": ledger.status(event_id)}))
        return 0 if outcome["state"] == "completed" else 1


def checkpoint_effect(s, authority, event):
    with authority.ledger() as ledger:
        cmd = ledger.command(event["command"])
        if cmd["state"] == "completed":
            return cmd["answer"]
        before, head = cmd["payload"]["before"], cmd["payload"]["target"]
        from publication_guard import current
        from publication_guard.gates import acknowledge, public_target
        public_target(s.repo.REPO, head)
        observed = checkpoint.remote_ref(s, "develop")
        if observed not in (before, head):
            if observed and authority.ancestor(head, observed):
                result = {
                    "state": "subsumed",
                    "selected": head,
                    "observed": observed,
                    "individualTransition": "unconfirmed",
                }
                with ledger.transaction():
                    ledger.answer(cmd["id"], "completed", result)
                return result
            raise WriterError(f"stale remote checkpoint expected {before}, observed {observed}")
        code = checkpoint.cmd_checkpoint(s, ["--rev", head], expected_remote=before)
        if code:
            raise WriterError(
                "the authoritative outgoing-history checkpoint check or remote lease refused this selection"
            )
        path = checkpoint.receipt_path(s, head)
        saved = json.loads(path.read_bytes()) if path.is_file() else {}
        if (saved.get("before"), saved.get("after")) != (before, head):
            raise WriterError("observed remote target has no matching checkpoint transition receipt")
        if guard := current(s.repo.REPO):
            acknowledge(guard, before, head)
        with ledger.transaction():
            result = ledger.fact(
                event["repository"],
                "DevelopCheckpointPublished",
                "remote/origin/develop",
                cmd["id"],
                {"before": before, "after": head, "receiptSha256": hashlib.sha256(path.read_bytes()).hexdigest()},
            )
            ledger.answer(cmd["id"], "completed", result)
        return result
