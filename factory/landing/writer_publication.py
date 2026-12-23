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
from factory.landing.commit_writer import LINE, WriterError, key
import promotion
from factory.landing import writer_effects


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


def _resume(command, skipped, state=None):
    if state is not None and (command["payload"]["promotion"], command["payload"]["tree"]) != (state["id"], state["tree"]):
        raise WriterError("local release state differs from the frozen request. Restore the original state or select a new revision")
    if command["payload"]["skip"] != skipped:
        raise WriterError("the test selection differs from the frozen promotion. Resume with the original "
                          "--skip-tests choice and reason, or select a new revision")
    return command


def record_request(s, authority, state, inventory, folder, skipped):
    repo = authority.baseline()["repository"]
    old, new = state["base"], state["commit"]
    logical = key([repo, "RequestPromotion", old, new])
    if inventory is None:
        # The exact Git tag and main history were observed after a lost acknowledgement.
        with authority.ledger() as ledger:
            prior = ledger.command(logical)
        if not prior or prior["payload"]["promotion"] != state["id"]:
            raise WriterError("no matching frozen request for the accepted promotion")
        return _resume(prior, skipped, state)
    from publication_guard.gates import public_target
    if not public_target(authority.root, new, promotion=True) and not authority.ancestor(new, authority.ref(LINE)):
        raise WriterError("the selected revision is outside the admitted canonical history")
    if problems := s.decisions.decision_problems(new):
        raise WriterError("the selected revision has unresolved decision provenance")
    marks = promotion.withheld_here(s, inventory, promotion.promotion_records.WorkspaceLogs(s))
    if marks:
        promotion.record_withheld(s, state, marks)
        inventory = promotion.inventory(s, old, new, test=None)
    problems = [item for item in inventory["open"] if not item.startswith("trace ")]
    if problems or inventory.get("archive_note"):
        raise promotion.Blocked("private evidence is incomplete: " + "; ".join(problems[:5]))
    cuts = [
        {"session": row["session"], "digest": row["digest"].removeprefix("sha256:"), "kind": row["kind"],
         "bytes": row["private"]["digest"]["bytes"]}
        for row in inventory["members"]["traces"]
        if row["disposition"] == "pending" and (row.get("evidence") or {}).get("state") != "unpublished"
    ]
    # Keep archive reads outside the ledger transaction. Retry uses the original sample and selection.
    with authority.ledger() as ledger:
        if prior := ledger.command(logical):
            return _resume(prior, skipped, state)
    sample = promotion.promotion_records.restore_sample(inventory["members"]["traces"])
    # The complete frozen selection is stable on retry even after an individual transfer changes disposition.
    with authority.ledger() as ledger:
        if prior := ledger.command(logical):
            return _resume(prior, skipped, state)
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
            "privateSample": sample,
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


def _withdrawal_path(sid, sha):
    return artifacts.home() / "publication-fences" / (destination(sid, sha) + ".withdrawn")


def fenced(s, sid, sha):
    return (sid, sha) in s.traces.withdrawn_logs() or _withdrawal_path(sid, sha).exists()


def check_publications(s, traces):
    """Recheck even reused public addresses after tests, before the tag is sent."""
    known = promotion.publications(s)
    for trace in traces:
        if trace["disposition"] != "public":
            continue
        sid = trace["session"]
        for digest in {trace["digest"], trace.get("resealed")} - {None}:
            sha = digest.removeprefix("sha256:")
            mark = _withdrawal_path(sid, sha)
            if mark.exists() or known.get((sid, digest), {}).get("disposition") in ("unpublished", "withdrawn"):
                raise promotion.Blocked("publication superseded by a take-down. Confirm withdrawal and select a new revision")


def mark_withdrawal(sid, sha, occurrence):
    target = _withdrawal_path(sid, sha)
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
    target = _withdrawal_path(sid, sha)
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
        target = _withdrawal_path(sid, name)
        doc = json.loads(target.read_bytes())
        artifacts.write_durably(target, json.dumps({**doc, "representations": names, "readback": "absent"}).encode())


def publish(s, authority, event, publisher=None):
    """Publish a single leased cut. A committed readback survives loss of the delivery acknowledgement."""
    from release_delivery import Publisher
    sid, sha = event["session"], event["digest"]
    with authority.ledger() as ledger:
        command = ledger.command(event["command"])
        if not command or command["kind"] != "RequestPromotion" or event["id"] not in command["payload"]["transfers"]:
            raise WriterError("no frozen promotion authorizes this public transfer")
        req = command["payload"]
        if event["id"] != key([event["command"], "public-transfer", sid, sha]):
            raise WriterError("trace differs from authorized event")
        if publisher and publisher.request != req:
            raise WriterError("transfer context belongs to another promotion")
        batch = publisher or Publisher(s, req)
        aggregate = destination(sid, sha)
        identity = key([event["repository"], "TracePublished", aggregate, event["id"]])
        with destination_lock(sid, sha):
            def guard(digest):
                if authority.mode()["mode"] != "active":
                    raise WriterError("publication is paused at the cutover barrier")
                if fenced(s, sid, sha) or (digest != sha and fenced(s, sid, digest)):
                    raise WriterError("public transfer superseded by withdrawal")
                if batch.deadline and time.monotonic() >= batch.deadline:
                    batch.authorize(authority)

            batch.authorize(authority)
            guard(sha)
            prior = ledger.lookup(event=identity)
            if prior:
                fields = prior[0]
                guard(fields["sha256"])
                _publish_facts(s, req, fields)
                return fields

            from capture_store import CaptureStore
            capture = CaptureStore()
            public = promotion.publications(s).get((sid, promotion.qualified(sha)), {})
            corrected = None if public.get("disposition") == "public" else capture.rendition(sid, sha, batch.redact)
            selected = corrected["sha256"] if corrected else sha
            fields = None
            if corrected:
                from served_logs import verified_length
                original_url = s.traces.log_url(sid, sha)
                served = verified_length(original_url, sha, cdn_folder=s.traces.cdn_folder)
                if served is not None:
                    # A prior PUT can have succeeded before its receipt was written. The named
                    # object is already public, so a later policy must not publish another copy.
                    fields = {"sha256": sha, "bytes": served, "url": original_url, "readback": "verified",
                              "origin": "already served", "puts": 0, "putBytes": 0, "scans": 0}
                    selected, corrected = sha, None
            if corrected:
                current = authority.ref(LINE)
                if current != req["target"]:
                    applicable = capture.rendition(sid, sha, s.state.Redactor(at=current))
                    if not applicable or applicable["sha256"] != selected:
                        raise WriterError("a later policy selection superseded this rendition")
                guard(selected)
                with contextlib.closing(artifacts.Archive()) as archive:
                    if not capture.assemble(sid, selected, corrected["cutId"], archive):
                        raise WriterError("missing private custody of corrected rendition")

            try:
                if fields is None:
                    fields = batch.transfer(sid, selected, guard)
            except Exception:
                if any(fenced(s, sid, d) for d in {sha, selected, *batch.attempted}):
                    retract(s, sid, sha, (selected, *batch.attempted))
                raise
            finally:
                if publisher is None:
                    batch.flush()
            represented = fields["sha256"]
            if any(fenced(s, sid, digest) for digest in {sha, selected, represented}):
                retract(s, sid, sha, (selected, represented))
                raise WriterError("withdrawal won during public transfer")
            if corrected and represented != selected:
                raise WriterError("uploader readback differs from the qualified successor")
            fields.update(named=sha, session=sid, revision=req["target"], verifiedAt=time.time())
            if corrected:
                fields.update(cutId=corrected["cutId"], locallyAvailableAt=corrected["availableAt"])
            with ledger.transaction():
                ledger.fact(event["repository"], "TracePublished", aggregate, event["id"], fields)
            _publish_facts(s, req, fields)
            return fields


def _publish_facts(s, req, fields):
    """Project the durable ledger receipt idempotently. Never resurrect a later take-down."""
    sid, named, represented = fields["session"], fields["named"], fields["sha256"]
    known = promotion.publications(s)
    by = "release " + req["promotion"]
    for sha in {named, represented}:
        if _withdrawal_path(sid, sha).exists():
            raise WriterError("public receipt superseded by a withdrawal fence")
        fact = known.get((sid, promotion.qualified(sha)))
        if fact and fact["disposition"] in ("withdrawn", "unpublished"):
            raise WriterError("public receipt superseded by a take-down")
    if named != represented:
        mapping = known.get((sid, promotion.qualified(named)))
        if mapping and mapping.get("as") != promotion.qualified(represented):
            raise WriterError("public representation conflicts with previous mapping")
        if not mapping:
            promotion.record_publication(s, sid, named, "resealed", by=by, **{"as": promotion.qualified(represented)},
                                         restored=fields.get("restored", 0), marked=fields.get("marked", 0),
                                         cut=fields.get("cutId"))
    public = known.get((sid, promotion.qualified(represented)))
    if public and public["disposition"] == "resealed" and named == represented:
        # A stale alias can outlive its destination. Never replace a live mapping or lift a withdrawal.
        successor = known.get((sid, public.get("as")))
        if successor and successor["disposition"] != "unpublished":
            raise WriterError("public representation conflicts with previous mapping")
        public = None
    if public and public.get("url") != fields["url"]:
        raise WriterError("public representation conflicts with previous publication")
    if not public:
        promotion.record_publication(s, sid, represented, "public", by=by, url=fields["url"],
                                     verified_how="read back through the CDN and hashed")


def _verified_work(s, cmd, ledger, repository):
    """Require a durable readback for each authorized identity, including deliveries done before restart."""
    req = cmd["payload"]
    delivered = {d["event"]: d for d in ledger.lookup(command=cmd["id"], deliveries=True)
                 if d["consumer"] == "public-transfer"}
    work = {"to_publish": len(req["transfers"]), "scans": 0, "puts": 0, "putBytes": 0, "from": {},
            "retries": sum(max(0, d["tries"] - 1) for d in delivered.values())}
    objects = set()
    for child, cut in zip(req["transfers"], req["cuts"], strict=True):
        if delivered.get(child, {}).get("state") != "done":
            raise WriterError("awaiting public transfer " + child)
        sid, sha = cut["session"], cut["digest"]
        identity = key([repository, "TracePublished", destination(sid, sha), child])
        found = ledger.lookup(event=identity)
        if not found or found[0].get("readback") != "verified":
            raise WriterError("missing verified readback for " + child)
        item = found[0]
        if (item["session"], item["named"], item["revision"]) != (sid, sha, req["target"]):
            raise WriterError("readback differs from the authorized transfer")
        represented = item["sha256"]
        if item["url"] != s.traces.log_url(sid, represented):
            raise WriterError("publication no longer matches its authorized readback")
        _publish_facts(s, req, item)
        objects.add((sid, represented))
        for name in ("scans", "puts", "putBytes"):
            work[name] += item.get(name, 0)
        source = item.get("origin", "previous delivery")
        work["from"][source] = work["from"].get(source, 0) + 1
    work["published"] = len(objects)
    if delivered:
        first = min(d["created"] for d in delivered.values())
        last = max(d["detail"]["verifiedAt"] for d in delivered.values())
        work["deliveryWallSeconds"] = round(max(0, last - first), 2)
    return work


def _seal_facts(s, traces):
    """Cover earlier attempts whose verified deliveries this range reused, including corrected names."""
    names = {(t["session"], t[field]) for t in traces for field in ("digest", "resealed") if t.get(field)}
    facts = [r for r in promotion._read(s, "publications.jsonl", required=True)
             if r.get("schema") == promotion.PUBLICATION_SCHEMA and (r["session"], r["digest"]) in names]
    if facts:
        occurrence = promotion.seal_publications(s, facts)
        if not occurrence:
            raise WriterError("could not archive publication facts")
        with contextlib.closing(artifacts.Archive()) as archive:
            archive.settle([occurrence])
            if not archive.releasable(occurrence):
                raise WriterError("awaiting private verification of publication facts")
    return len(facts)


def finalize(s, authority, event):
    from promotion_records import Blocked

    with authority.ledger() as ledger:
        cmd = ledger.command(event["command"])
        if cmd["state"] == "completed":
            return cmd["answer"]
        req = cmd["payload"]

        def closed(state, doc, folder):
            _resume(cmd, req["skip"], state)
            # Only a new push needs to replay facts. A lost acknowledgement after a successful
            # push must leave subsequent withdrawal decisions alone.
            work = _verified_work(s, cmd, ledger, event["repository"])
            if any(row["disposition"] == "pending" for row in doc["members"]["traces"]):
                doc = promotion.inventory(s, req["base"], req["target"], test=None)
            if key([[r["session"], r["digest"], r["kind"]] for r in doc["members"]["traces"]]) != req["inventory"]:
                raise Blocked("promotion inventory differs from the authorized trace identities")
            if any(row["disposition"] == "pending" for row in doc["members"]["traces"]):
                raise Blocked("a trace in the frozen range still needs its authorized disposition")
            check_publications(s, doc["members"]["traces"])
            work["facts"] = _seal_facts(s, doc["members"]["traces"])
            state.pop("work", None)  # counts are reconstructed for the whole command on every attempt
            return work

        bound = replace(s, operations=replace(s.operations, publish_pending_logs=closed))
        code = promotion._release(bound, req["target"], False, req["skip"], expected_base=req["base"])
        if code:
            record = promotion._load(promotion.state_path(s, req["base"], req["target"])) or {}
            raise WriterError((record.get("last_failure") or {}).get("reason") or "the promotion gate has not cleared")
        remote = promotion.observed(s, promotion.tag_name(req["target"]))
        state = promotion._load(promotion.state_path(s, req["base"], req["target"])) or {}
        if (state.get("stage") != "promoted" or state.get("id") != req["promotion"]
                or remote["tag"] != (state.get("tag") or {}).get("object")
                or remote["tag_commit"] != req["target"] or not authority.ancestor(req["target"], remote["main"])):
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


def _recover_command(s, authority, revision):
    """The remote accepted the update before the final lease or ledger transaction settled."""
    from publication_guard.gates import selected
    target = (selected(s, revision, promotion=True) or checkpoint.resolve(s, revision))["commit"]
    with authority.ledger() as ledger:
        for row in ledger.db.execute("""SELECT id FROM commands WHERE kind='RequestPromotion'
                AND json_extract(payload,'$.target')=? ORDER BY rowid DESC""", (target,)):
            cmd = ledger.command(row[0])
            req = cmd["payload"]
            state = promotion._load(promotion.state_path(s, req["base"], target)) or {}
            if state.get("stage") == "promoted" and state.get("id") == req["promotion"]:
                return cmd
    return None


def _drain(s, authority, cmd):
    """Keep other deliveries moving while retryable requests cool down. Never reset live leases."""
    from release_delivery import Publisher
    req = cmd["payload"]
    batch = Publisher(s, req)
    began = time.monotonic()
    sizes = {event: cut.get("bytes", 0) for event, cut in zip(req["transfers"], req["cuts"], strict=True)}
    total = sum(sizes.values())
    pending = set(sizes)
    initial = None
    last = 0
    retries = 0

    def report(force=False):
        nonlocal last
        now = time.monotonic()
        if not force and now - last < 10:
            return
        last = now
        remaining = sum(sizes[e] for e in pending)
        rate = ((initial or 0) - remaining) / max(.001, now - began)
        print(json.dumps({"promotion": req["promotion"], "verified": len(sizes) - len(pending),
                          "total": len(sizes), "expandedBytes": total, "remainingBytes": remaining,
                          "retries": retries, "expandedBytesPerSecond": round(rate),
                          "etaSeconds": round(remaining / rate) if rate > 0 else None}), flush=True)

    try:
        while pending:
            with authority.ledger() as ledger:
                rows = [d for d in ledger.lookup(command=cmd["id"], deliveries=True)
                        if d["consumer"] == "public-transfer" and d["event"] in pending]
            if len(rows) != len(pending):
                raise WriterError("incomplete delivery ledger")
            pending.difference_update(d["event"] for d in rows if d["state"] == "done")
            if initial is None:
                initial = sum(sizes[e] for e in pending)
                retries = sum(max(0, d["tries"] - 1) for d in rows)
            report()
            if not pending:
                break
            active = [d for d in rows if d["event"] in pending]
            if any(d["state"] in ("blocked", "waiting") for d in active):
                raise WriterError("publication blocked. Inspect writer status --command " + cmd["id"])
            def due(d):
                return d["expiry"] if d["state"] == "leased" else d["due"]
            ready = [d["event"] for d in active if due(d) <= time.time()]
            if not ready:
                time.sleep(max(.1, min(10, min(map(due, active)) - time.time())))
                continue
            for identity in ready:
                result = writer_effects.work(authority, "public-transfer", lambda e: publish(s, authority, e, batch),
                                             event=identity, lease_seconds=120)
                if not result:
                    if authority.mode()["mode"] != "active":
                        raise WriterError("publication paused")
                    continue
                if result[0]["state"] == "done":
                    pending.remove(identity)
                else:
                    retries += 1
                    batch.remaining = 0
                    print(json.dumps(result[0]), flush=True)
                    if result[0]["state"] == "blocked":
                        return 1
                report()
    finally:
        batch.flush()
    report(True)
    return 0


def release(s, authority, revision, skipped, queue_only):
    # Whoever has no terminal is no person either: a timer or a service has no agent's mark, and may not promote.
    if not s.state.person_at_terminal() and not s.traces.rehearsal_state():
        raise WriterError("a promotion request needs the operator's selection, at their own terminal")
    made = []
    code = promotion._release(
        s, revision, False, skipped,
        request=lambda state, doc, folder: made.append(record_request(s, authority, state, doc, folder, skipped)),
    )
    if code:
        return code
    cmd = made[0] if made else _recover_command(s, authority, revision)
    if not cmd:
        return 0
    if cmd["state"] != "completed":
        _resume(cmd, skipped)
    print(json.dumps({"promotionRequest": cmd["id"], "state": cmd["state"], "target": cmd["payload"]["target"]}), flush=True)
    if queue_only:
        return 0
    if cmd["state"] != "completed" and _drain(s, authority, cmd):
        return 1
    identity = key([authority.baseline()["repository"], "RequestPromotion", cmd["id"]])
    with authority.ledger() as ledger:
        ledger.retry(identity, "promotion-finalize")
    while True:
        receipts = writer_effects.work(authority, "promotion-finalize", lambda e: finalize(s, authority, e),
                                       event=identity, lease_seconds=120)
        if any(row["state"] != "done" for row in receipts):
            print(json.dumps(receipts))
            return 1
        with authority.ledger() as ledger:
            if ledger.command(cmd["id"])["state"] == "completed":
                return 0
            if not any(r["state"] == "leased" for r in ledger.status(identity)):
                return 1
        if authority.mode()["mode"] != "active":
            return 1
        time.sleep(2)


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
