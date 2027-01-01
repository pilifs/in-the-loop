"""Publish the reviewed definition and journal before allowing a start.

The queue intent includes the exact journal filenames. Only the short reservation
needs the handover lock. Commit and readback can be retried on the same request.
"""
from __future__ import annotations

import contextlib
import copy
import json
import os
import sys
from pathlib import Path

from factory.base import brief_paths
from factory.briefs import brief_artifacts as artifacts
from factory.briefs import brief_inbox as inbox
from factory.briefs import durable_brief as db
from factory.briefs import early_setup
from factory.briefs import queue_state as state
from factory.briefs.queue_settings import Problem
from factory.landing import writer_workspace


def owner(api, root):
    api.person_or_watcher("admitting a reviewed brief")
    if root != state.watcher_root(root):
        raise Problem("apply intake decisions in the default watcher checkout")


def find(data, name):
    entry = next((e for e in data["entries"] if e["name"] == name and e.get("state") != "removed" and e.get("intake")), None)
    if not entry:
        raise Problem(f"no reviewed admission for {name}")
    return entry


def stored(root, request):
    if not isinstance(request, str) or not db.HEX64.fullmatch(request):
        raise Problem("invalid intake request identity")
    path = inbox.private(root) / (request + ".md")
    inbox.safe_dir(root, path)
    return path


def cleanup(root, marker, meta):
    """Only reclaim verified staging copies. Leave unrelated files and changes alone."""
    document = stored(root, marker["request"])
    stage = document.with_suffix("")
    files = {document: marker["documentSha256"]}
    if meta and meta["enabled"] and stage.exists():
        folder = stage / Path(meta["router"]).parent
        files.update({folder / name: digest for name, digest in meta["pins"].items()})
    for path, digest in files.items():
        with contextlib.suppress(OSError, Problem):
            inbox.safe_dir(root, path)
            if db.sha256_bytes(inbox.read(path)) != digest:
                continue
            path.unlink()
            for parent in path.parents:
                if not parent.is_relative_to(stage):
                    break
                parent.rmdir()


def journal(api, args, entry, view):
    where, other = api.position(args)
    name = entry["name"]
    decision = {"time": api.now(), "by": api.who(), "name": name, "reason": args.reason,
                "definitionSha256": view["definitionSha256"], "revision": view["revision"]}
    order = {"position": where, "other": other} if where else {}
    if args.operation == "preview":
        return [{**decision, "action": "add", "copy": entry["copy"], "source": entry["copy"],
                 "settingsBy": "durable", "kind": entry["kind"],
                 "settings": {"earlySetup": view["settings"]["earlySetup"],
                              **({"ending": "open"} if view["settings"]["ending"] == "open" else {})},
                 "mode": view["mode"], "received": entry["intake"]["received"], **order}]
    rows = [{**decision, "action": "set", "settings": {k: v["to"] for k, v in view["changes"].items()
                                                      if k not in api.TEXT_KEYS}}]
    if where:
        rows.append({**decision, "action": "move", **order})
    return rows


def serial(api, root):
    return api.locks.held(inbox.private(root) / "delivery.lock", name="brief intake", by=api.who(),
                          what="publishing a reviewed brief", wait=api.LOCK_WAIT)


def apply(api, root, args, prepare):
    owner(api, root)
    with serial(api, root):
        receipt, paths = _apply(api, root, args, prepare)
    return observed(root, receipt, paths)


def observed(root, receipt, paths):
    """Observe a new confirmation only after releasing the delivery and queue locks."""
    if receipt.get("admitted") and os.environ.get("ITL_EVENT_CLI"):
        try:
            import intake_events
            intake_events.record(root, receipt, paths)
        except Exception as exc:
            # The decision is durable. Do not retry admission or expose private error detail.
            print(f"ITL admission gap ({type(exc).__name__}). Save the receipt for import-brief.", file=sys.stderr)
    return receipt


def _apply(api, root, args, prepare):
    auto = getattr(args, "automatic", None)
    expected = args.confirm or auto
    data = state.read(root)
    prior = next((e for e in data["entries"] if e.get("intake", {}).get("request") == expected), None)
    if prior:
        if prior["intake"].get("reviewAmendment"):
            return {"name": prior["name"], "alreadyAdmitted": True, "revision": prior["intake"]["commit"]}, []
        return _finish(api, root, prior["name"])
    if args.operation == "update" and args.confirm:
        prior = next((e for e in data["entries"] if e["name"] == args.target and
                      e.get("intake", {}).get("reviewAmendment", {}).get("request") == expected), None)
        if prior:
            return _finish(api, root, prior["name"])
    view, entry, doc, source = prepare(api, root, copy.deepcopy(data), args)
    if view["preview"] != expected:
        raise Problem("stale preview. Review the current submission, settings and position again")
    if auto:
        if view["mode"] != "auto" or not args.reason.strip():
            raise Problem("automatic admission needs an explicit auto drop and a public reason")
        row = next((row for row, _ in inbox.submissions(root, data, only=(view["mode"], source))), {})
        if row.get("status") != "needs watcher assessment":
            raise Problem("automatic submission is still settling or needs attention")
        if view["settings"]["earlySetup"] == "yes" and view["origins"]["earlySetup"] != "review override":
            raise Problem("earlySetup requires interactive confirmation or an explicit watcher override authorized by the user")
        if view["warnings"]:
            raise Problem("review these warnings with the user before confirming manually")
    if view.get("reviewAmendment"):
        # Keep the same input selection. Serialize the settings save with both
        # handover and launch reservation, then publish only its audit record.
        with api.handover_lock(root), api.queue_lock(root, "confirming a review amendment"):
            state.recover_audit(root)
            authority = writer_workspace.configured(root)
            if not authority:
                raise Problem("the writer selection is unavailable")
            with authority.lock():
                data = state.read(root)
                before = copy.deepcopy(data)
                current, entry, _, _ = prepare(api, root, data, args, confirming=True)
                if current["preview"] != expected:
                    raise Problem("stale review amendment. Preview the stopped domain again")
                amendment = dict(current["reviewAmendment"], request=expected)
                pin = amendment.get("templateSha256")
                if pin and pin != entry["intake"].get("reviewAmendment", {}).get("templateSha256"):
                    from factory.briefs import writer_runs
                    template = inbox.read(root / api.single_run.REVIEW_TEMPLATE)
                    if db.sha256_bytes(template) != pin:
                        raise Problem("the review template changed before confirmation")
                    writer_runs.input_file(authority, template)
                state.update_entry(entry, intake=dict(entry["intake"], pending=True, reviewAmendment=amendment))
                decision, = journal(api, args, entry, current)
                # This is an override on the queue. Only an original intake
                # decision identifies a newly admitted definition for ITL.
                del decision["definitionSha256"]
                decision["reviewAmendment"] = dict(amendment)
                state.write(root, data, before=before, intake=amendment, records=[decision])
        return _finish(api, root, entry["name"])
    staged = stored(root, expected)
    db.write_atomic(staged, doc["raw"])
    metadata = view["artifacts"]
    if metadata.get("enabled") and not (root / metadata["router"]).parent.exists():
        artifacts.stage(inbox.private(root) / expected, source, metadata)
    else:
        artifacts.check(root, metadata)
    # Serialize with the launch decision, not with the commit and the agent's review.
    with api.handover_lock(root), api.queue_lock(root, "reserving a reviewed brief"):
        state.recover_audit(root)
        data = state.read(root)
        before = copy.deepcopy(data)
        with state.collecting() as events:
            current, entry, _, _ = prepare(api, root, data, args, confirming=True)
        if current["preview"] != expected:
            raise Problem("the reviewed plan changed before reservation. Preview it again")
        marker = {**entry["intake"], "documentSha256": db.sha256_bytes(doc["raw"].encode())}
        state.update_entry(entry, intake=marker)
        # The original preparation remains attached while publication is
        # pending. The runner must stop admitting new work for this entry.
        early_setup.reconcile(root, data)
        with contextlib.ExitStack() as stack:
            if authority := writer_workspace.configured(root):
                from factory.briefs import writer_runs
                selected = writer_runs.freeze_entry(authority, root, entry, staged)
                stack.enter_context(writer_runs.intake_reservation(authority, entry))
                state.update_entry(entry, approvedBrief=selected)
            api.revoke_before_save(root, before, data)
            state.write(root, data, before=before, events=events, intake=entry["intake"],
                        records=journal(api, args, entry, current))
        api.write_permits(root, data)
    return _finish(api, root, entry["name"])


def verify(api, root, entry, paths, meta):
    rev = api.Landed(root).commit
    if not rev:
        raise Problem("cannot verify the canonical intake commit. Resume after the line is available")
    for path in paths:
        raw = inbox.read(root / path)
        if api.landed_bytes(root, path, rev) != raw:
            raise Problem(f"{path} is not committed as reviewed. Admission remains pending")
    artifacts.check(root, meta, revision=rev)
    return rev


def finish(api, root, name):
    owner(api, root)
    with serial(api, root):
        receipt, paths = _finish(api, root, name)
    return observed(root, receipt, paths)


def _review_journal(root, entry, amendment, effective):
    """A valid shard for a different confirmation cannot clear this pending amendment."""
    paths = amendment.get("journal")
    failure = "the saved review decision changed before publication"
    if not isinstance(paths, list) or len(paths) != 1 or not isinstance(paths[0], str):
        raise Problem(failure)
    path = Path(paths[0])
    try:
        match = state.JOURNAL_NAME.fullmatch(path.relative_to(state.JOURNAL_DIR).as_posix())
        if not match or path.as_posix() != paths[0]:
            raise Problem(failure)
        inbox.safe_dir(root, path)
        raw = inbox.read(root / path)
        decision = json.loads(raw)
    except (OSError, ValueError, RecursionError):
        raise Problem(failure) from None
    intent = {k: v for k, v in amendment.items() if k not in ("journal", "commit")}
    if (db.sha256_bytes(raw)[:12] != match[4] or not isinstance(decision, dict)
            or decision.get("action") != "set" or decision.get("name") != entry["name"]
            or decision.get("reviewAmendment") != intent
            or not isinstance(decision.get("settings"), dict) or not decision["settings"]
            or any(k not in effective or effective[k] != v for k, v in decision["settings"].items())):
        raise Problem(failure)
    return paths


def _finish(api, root, name):
    with api.queue_lock(root, "reading an intake receipt"):
        state.recover_audit(root)
        data = state.read(root)
        entry = find(data, name)
    marker = entry["intake"]
    if amendment := marker.get("reviewAmendment"):
        if amendment.get("commit"):
            return {"name": name, "alreadyUpdated": True, "commit": amendment["commit"]}, []
        paths = _review_journal(root, entry, amendment, api.effective(data, entry))
        api.commit(root, paths, f"Record the review settings for {name}",
                   "Confirm the queue override for the stopped domain while preserving its admitted input.")
        rev = verify(api, root, entry, paths, None)
        with api.locked(root, "accepting a review amendment") as data:
            current = find(data, name)
            if current != entry:
                raise Problem("the pending review changed during commit. Check it before resuming")
            state.update_entry(current, intake=dict(marker, pending=False, reviewAmendment=dict(amendment, commit=rev)))
        return {"name": name, "settingsUpdated": True, "commit": rev,
                "definitionSha256": amendment["definitionSha256"], "starts": 0}, []
    if not marker.get("pending"):
        return {"name": name, "alreadyAdmitted": True, "revision": marker["commit"]}, []
    path = root / entry["copy"]
    inbox.safe_dir(root, path)
    brief_paths.check_destination(root, entry["copy"])
    payload = inbox.read(stored(root, marker["request"]))
    if db.sha256_bytes(payload) != marker["documentSha256"]:
        raise Problem("the saved intake definition changed")
    doc = db.parse(payload.decode(), check_plan=True)
    if not db.admitted_as(doc, entry):
        raise Problem("the saved intake and queued definition disagree")
    if path.exists() and inbox.read(path) != payload:
        if db.sha256_bytes(inbox.read(path)) != marker["replaces"]:
            raise Problem("the destination changed since review. Preserve it before resuming")
    if not path.exists() or inbox.read(path) != payload:
        db.write_atomic(path, payload.decode())
    meta = entry["durableBrief"].get("artifacts")
    if meta and meta["enabled"]:
        directory = Path(meta["router"]).parent
        target = root / directory
        inbox.safe_dir(root, target)
        if not target.exists():
            staged = inbox.private(root) / marker["request"]
            artifacts.install(staged, root, meta)
    artifacts.check(root, meta)
    paths = [entry["copy"], *marker["journal"]]
    extra = [str(Path(meta["router"]).parent / p) for p in meta["pins"]] if meta and meta["enabled"] else []
    api.commit(root, [*paths, *extra], f"Record the reviewed brief {name}",
               f"Admit revision {doc['header']['revision']} of {name} with its frozen plan and queue decision.")
    rev = verify(api, root, entry, paths, meta)
    # The standard edit wrapper rechecks preparation after pending clears
    # and republishes the runner gate with the resulting state.
    with api.locked(root, "accepting an intake receipt") as data:
        current = find(data, name)
        if current != entry or db.sha256_bytes(inbox.read(path)) != marker["documentSha256"]:
            raise Problem("the pending entry changed during commit. Check it before resuming")
        if authority := writer_workspace.configured(root):
            from factory.briefs import writer_runs
            writer_runs.confirm_intake(authority, root, current)
        state.update_entry(current, intake={**marker, "pending": False, "commit": rev})
    with contextlib.suppress(OSError, Problem):
        cleanup(root, marker, meta)
    return {"name": name, "copy": entry["copy"], "admitted": True, "commit": rev,
            "definitionSha256": doc["definitionSha256"], "starts": 0}, marker["journal"]
