"""Durable run inputs, exact parent qualification and once-only controller launch reservations."""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import io
import json
from pathlib import Path
import re
import sys

import artifacts
from factory.landing.commit_writer import LINE, WriterError, full_sha, identifier, key
from factory.briefs import dead_letter
from factory.briefs import planned_hold
from factory.briefs import queue_order
from factory.briefs import queue_state
import run_common
from factory.briefs.run_record import Run
from factory.landing.writer_checks import Evidence
from factory.briefs import launch_look
from factory.briefs import writer_polls


def release_host_budget(root, run_name):
    """Release any shared host-budget controller slot held by a writer-launched run."""
    if not run_name:
        return
    from factory.briefs import machine_budget

    with contextlib.suppress(Exception):
        budget = machine_budget.HostBudget(root)
        if budget is not None:
            budget.release(run_name)


def parent_check(authority, services, revision, generation):
    base = authority.baseline()["after"]
    full_sha(revision)
    if not authority.ancestor(base, revision):
        raise WriterError("selected parent is outside the checked baseline")
    if revision == base:
        return {"parent": revision, "baseline": base, "generation": generation, "visitedBindings": []}
    if known := authority.checked_parent(revision):
        if not authority.ancestor(revision, authority.ref(LINE)):
            raise WriterError("the checked parent no longer identifies the canonical selection")
        base = known
    commits = authority.call("rev-list", revision, "--not", base).decode().splitlines()
    check = Evidence(authority, services)
    bindings, legacy = check.bindings(base, revision, commits, authority.changes(base, revision))
    if not authority.ancestor(revision, authority.ref(LINE)):
        raise WriterError("selected parent is not admitted on the canonical line")
    cuts = []
    if bindings:
        with contextlib.closing(artifacts.Archive()) as archive:
            for sid, sha, info, policy in bindings:
                if info.get("withdrawn") or info.get("cutId"):
                    cut = check.custody(archive, sid, sha, info, policy, revision)
                else:
                    held = archive.object_path("ordinary", sha, "gzip")
                    if not held.is_file() or artifacts.verified_trace(held, sha) is None:
                        raise WriterError(
                            f"missing local payload custody at {revision} for session {sid} {sha}. The archive owner supplies it"
                        )
                    cut = {"session": sid, "sha256": sha, "bytes": info.get("bytes")}
                cuts.append(cut)
    return {
        "parent": revision,
        "baseline": base,
        "generation": generation,
        "visitedBindings": cuts,
        "legacyLinks": legacy,
    }


def input_file(authority, raw):
    digest = hashlib.sha256(raw).hexdigest()
    folder = authority.directory / "run-inputs"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / digest
    if not path.exists():
        artifacts.write_durably(path, raw, replace=False)
        path.chmod(0o600)
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise WriterError("retained run input digest differs")
    return path


def _brief_custody_bytes(raw: bytes) -> tuple[bytes, dict]:
    """Extract canonical definition-only bytes for a durable brief so delivery/result annotations never break
    raw-file launch custody, while legacy briefs keep exact raw-byte custody unchanged."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw, {}
    from factory.briefs import durable_brief
    if not durable_brief.is_durable_text(text):
        return raw, {}
    try:
        doc = durable_brief.parse(text, strict=True)
    except durable_brief.Problem as exc:
        raise WriterError(f"invalid durable brief: {exc}") from None
    return (
        durable_brief.render_definition_only(doc).encode("utf-8"),
        {
            "definitionSha256": doc["definitionSha256"],
            "briefId": doc["header"]["briefId"],
            "revision": doc["header"]["revision"],
        },
    )


def freeze_entry(authority, root, entry, source=None):
    source = Path(source or root / entry["copy"])
    payload_bytes, meta = _brief_custody_bytes(source.read_bytes())
    stored = input_file(authority, payload_bytes)
    return {
        "digest": stored.name,
        "copy": entry["copy"],
        "generation": entry.get("generation") or 0,
        "prerequisite": None,
        **meta,
    }


def brief_file(authority, decision):
    parts = []
    for digest in [decision["digest"], *(item["digest"] for item in decision.get("annotations", []))]:
        parts.append(retained_input(authority, digest).read_bytes())
    return input_file(authority, b"\n\n".join(parts))


def retained_input(authority, digest):
    if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
        raise WriterError("invalid retained input identity")
    path = authority.directory / "run-inputs" / digest
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise WriterError("retained run input differs from its digest")
    return path


def replace_brief(authority, root, name, source, expected):
    from factory.briefs import brief_queue

    with brief_queue.locked(root) as data:
        matches = [entry for entry in data.get("entries", []) if entry["name"] == name]
        if len(matches) != 1:
            raise WriterError("brief replacement needs one named queue entry")
        entry = matches[0]
        if entry.get("intake"):
            raise WriterError("use brief_queue.py intake update for a reviewed brief")
        old = entry.get("approvedBrief") or {"digest": hashlib.sha256(_brief_custody_bytes((root / entry["copy"]).read_bytes())[0]).hexdigest()}
        expected_ok = old["digest"] == expected or (old.get("definitionSha256") and old["definitionSha256"] == expected)
        if not expected_ok or any(step.endswith("-start") for step in entry.get("done", [])):
            raise WriterError("brief selection is stale or its generation already started")
        selected = freeze_entry(authority, root, entry, source)
        selected["replaces"] = old["digest"]
        with authority.lock(), authority.ledger() as ledger:
            started = ledger.db.execute(
                """SELECT 1 FROM commands WHERE kind='ContinueRun'
                AND json_extract(payload,'$.entry')=? AND json_extract(payload,'$.memberGeneration')=?
                AND json_extract(payload,'$.earlySetup') IS NULL
                AND state IN ('launching','launch_unknown','started','completed') LIMIT 1""",
                (name, entry.get("generation") or 0),
            ).fetchone()
            if started:
                raise WriterError("the approved generation already has a launch reservation")
            group = "brief/" + name
            current = ledger.selected(group)
            payload = ledger.command(current["command"])["payload"] if current["command"] else {}
            if payload != selected:
                if payload and payload["digest"] != old["digest"]:
                    raise WriterError("brief selection changed concurrently")
                ledger.issue(
                    authority.baseline()["repository"],
                    key([group, current["generation"], selected]),
                    "ApproveBriefGeneration",
                    group,
                    selected,
                    [],
                    immediate=True,
                    expected=current["generation"],
                )
            queue_state.update_entry(entry, approvedBrief=selected)
        return selected


def brief_at(authority, root, entry, generation):
    """Store the separately authorized copy once. A later source edit never replaces a queued brief."""
    copy = entry.get("copy")
    if not copy:
        return None
    if selected := entry.get("approvedBrief"):
        if not re.fullmatch("[0-9a-f]{64}", selected["digest"]):
            raise WriterError("invalid approved brief identity")
        held = authority.directory / "run-inputs" / selected["digest"]
        if not held.is_file():
            payload_bytes, meta = _brief_custody_bytes((root / copy).read_bytes())
            restored = input_file(authority, payload_bytes)
            if restored.name != selected["digest"] or (
                selected.get("definitionSha256") and meta.get("definitionSha256") != selected["definitionSha256"]
            ):
                raise WriterError("approved brief bytes are missing. Restore their recorded input")
        if hashlib.sha256(held.read_bytes()).hexdigest() != selected["digest"]:
            raise WriterError("approved brief bytes differ from their identity")
        return selected
    group = "brief/" + entry["name"]
    with authority.ledger() as ledger:
        selected = ledger.selected(group)
        if selected["command"]:
            return ledger.command(selected["command"])["payload"]
        path = (root / copy).resolve()
        if not path.is_relative_to(root.resolve()):
            raise WriterError("queued copy leaves the repository")
        outside = Path(entry.get("source") or copy).expanduser()
        if not outside.is_absolute():
            outside = root / outside
        outside = outside.resolve()
        approved_roots = (root.resolve(), Path.home() / "code/scripts/analysis")
        path_bytes, path_meta = _brief_custody_bytes(path.read_bytes())
        if outside != path and (
            outside.suffix.lower() not in (".md", ".txt")
            or not any(outside.is_relative_to(allowed) for allowed in approved_roots)
            or not outside.is_file()
            or _brief_custody_bytes(outside.read_bytes())[0] != path_bytes
        ):
            raise WriterError("existing queue entry requires an explicit source choice for " + entry["name"])
        frozen = input_file(authority, path_bytes)
        payload = {
            "digest": frozen.name,
            "copy": copy,
            "memberGeneration": generation,
            "prerequisite": None,
            "source": authority.ref(LINE),
            **path_meta,
        }
        return ledger.issue(
            authority.baseline()["repository"],
            key([group, payload]),
            "ApproveBriefGeneration",
            group,
            payload,
            [],
            immediate=True,
            expected=0,
        )["payload"]


def review_origin(ledger, root, entry, domain, workspace, generation, brief):
    """A reviewer inherits a completed domain leg, even after the integration line advances."""
    if (not entry or entry.get("state") not in ("domain", "review", "final")
            or not domain or (entry.get("runs") or {}).get("domain") != domain
            or "domain-land" in entry.get("done", ())
            or (entry.get("reviewNote") or {}).get("status") == "waived"):
        raise WriterError("review no longer belongs to the active domain run")
    record = Run(root, domain).read()
    selected = ledger.selected("run/" + domain)["command"]
    if not selected or selected != record.get("launchIntent") or record.get("landed"):
        raise WriterError("review needs the current unlanded domain leg")
    cmd = ledger.command(selected)
    source = cmd["payload"]
    if (cmd["state"] != "completed" or cmd["answer"]["id"] != record.get("endedLegReceipt")
            or source["phase"] != "domain" or source["entry"] != entry["name"]
            or source["memberGeneration"] != generation or source["parent"] != record.get("startRevision")
            or not workspace or record.get("workspace") != workspace
            or (source.get("brief") or {}).get("digest") != (brief or {}).get("digest")):
        raise WriterError("review does not match the completed domain leg, workspace and brief")
    return {"domain": domain, "receipt": cmd["answer"]["id"], "base": source["parent"], "workspace": workspace}


def amendment_origin(authority, run, entry, successors, *, restart=False):
    """A settings change can only follow an acknowledged exit, never a launch in flight."""
    from factory.landing.writer_ledger import Ledger

    generation = entry.get("generation") or 0
    record = run.read()
    loop = record.get("loop") or {}
    approved = entry["approvedBrief"]
    if (not record.get("session") or not loop.get("ended") or run.running() or _loop_lock_held(run)
            or record.get("memberGeneration") != generation or loop.get("launchIntent") != record.get("launchIntent")
            or (record.get("queue") or {}).get("definitionSha256") != approved["definitionSha256"]):
        raise WriterError("a review amendment needs a stopped domain and its selected completion")
    with Ledger(authority.directory / "events.sqlite", readonly=True) as ledger:
        if restart and not confirmed_stop(authority, run, entry, ledger=ledger):
            raise WriterError("restart requires the selected explicit stop --now receipt")
        origin = review_origin(ledger, run.root, entry, run.name, record.get("workspace"), generation, approved)
        command = ledger.command(record["launchIntent"])
        receipt = command["answer"]
        if (command["kind"] != "ContinueRun" or receipt.get("kind") != "AgentLegEnded"
                or receipt.get("cause") != command["id"] or receipt.get("run") != run.name
                or receipt.get("memberGeneration") != generation or receipt.get("leg") != command["payload"]["leg"]
                or receipt.get("status") != loop.get("status") or _live_controller_pid(run, command)):
            raise WriterError("domain completion no longer matches the stopped controller")
        approval = ledger.selected("brief/" + entry["name"])
        selected = ledger.command(approval["command"])
        if not selected or selected["payload"].get("digest") != approved["digest"]:
            raise WriterError("the writer no longer selects this approved brief")
        for name in successors:
            next_run = Run(run.root, name)
            choice = ledger.selected("run/" + name)["command"]
            if next_run.read().get("session") or choice and ledger.command(choice)["state"] != "cancelled":
                raise WriterError("a review or final run is already started or reserved")
        if ledger.db.execute("""SELECT 1 FROM commands WHERE kind='ContinueRun'
                AND json_extract(payload,'$.entry')=? AND json_extract(payload,'$.memberGeneration')=?
                AND json_extract(payload,'$.phase') IN ('review','final') AND state!='cancelled' LIMIT 1""",
                (entry["name"], generation)).fetchone():
            raise WriterError("this domain has a competing review or final launch")
        if ledger.db.execute("""SELECT 1 FROM commands WHERE kind='FinishRun'
                AND json_extract(payload,'$.leg')=? AND state!='cancelled' LIMIT 1""", (command["id"],)).fetchone():
            raise WriterError("a handover has already been requested for this domain leg")
    return dict(origin, generation=generation, approval=approval["generation"])


def _finished_review(ledger, root, entry, workspace, generation, brief):
    """Use both selected controllers, never just a stopped local process."""
    runs = entry.get("runs") or {}
    domain, reviewer = runs.get("domain"), runs.get("review")
    if (entry.get("state") not in ("review", "final") or "review-start" not in entry.get("done", ())
            or not domain or not reviewer or not workspace):
        raise WriterError("final review needs an active review handover")
    origin = review_origin(ledger, root, entry, domain, workspace, generation, brief)
    selected = ledger.command(ledger.selected("run/" + reviewer)["command"])
    fix = Run(root, reviewer)
    record = fix.read()
    source = selected["payload"] if selected else {}
    prior = source.get("review") or {}
    if (not selected or selected["state"] != "completed" or record.get("launchIntent") != selected["id"]
            or selected["answer"]["id"] != record.get("endedLegReceipt")
            or source.get("phase") != "review" or source.get("entry") != entry["name"]
            or source.get("memberGeneration") != generation or record.get("workspace") != workspace
            or any(prior.get(k) != v for k, v in origin.items())
            or record.get("landed") or fix.running() or Run(root, domain).running()):
        raise WriterError("final review needs the matching completed reviewer leg")
    start = full_sha((record.get("review") or {}).get("head"))
    if start != prior.get("initialHead", prior["head"]):
        raise WriterError("the review no longer matches its initial selection")
    return {**origin, "reviewReceipt": selected["answer"]["id"], "reviewStart": prior["head"], "initialHead": start}


def _recorded_brief(authority, ledger, entry):
    """What `brief_at` gives for a brief on record. It stores nothing and refuses where `brief_at` would make up for a gap."""
    if not entry.get("copy"):
        return None
    if selected := entry.get("approvedBrief"):
        if not (authority.directory / "run-inputs" / selected["digest"]).is_file():
            raise WriterError("the text of its approved brief is missing")
        retained_input(authority, selected["digest"])
        return selected
    if not (command := ledger.selected("brief/" + entry["name"])["command"]):
        raise WriterError("the approval of its brief is not on record")
    return ledger.command(command)["payload"]


def check_finished_review(authority, root, entry, *, look_only=False):
    """A skip or advisory failure needs the same predecessor receipts as a final launch. LOOK_ONLY stores nothing."""
    generation = entry.get("generation") or 0
    brief = None if look_only else brief_at(authority, root, entry, generation)
    workspace = Run(root, entry["runs"]["domain"]).read().get("workspace")
    with authority.ledger() as ledger:
        if look_only:
            brief = _recorded_brief(authority, ledger, entry)
        return _finished_review(ledger, root, entry, workspace, generation, brief)["initialHead"]


def _final_origin(ledger, run, entry, workspace, generation, brief, handover, *, completing=False):
    origin = _finished_review(ledger, run.root, entry, workspace, generation, brief)
    runs = entry["runs"]
    status = (entry.get("finalNote") or {}).get("status")
    session = Run(run.root, origin["domain"]).read().get("session")
    if (not session or run.name in (runs["domain"], runs["review"]) or runs.get("final") not in (None, run.name)
            or (status in ("skipped", "warning", "ok") and not completing)
            or handover.get("base") != origin["initialHead"] or handover.get("base") == handover.get("head")
            or handover.get("domainRun") != runs["domain"] or handover.get("reviewRun") != runs["review"]):
        raise WriterError("final review no longer belongs to the active review")
    return {**origin, "finalReview": handover, "session": session}


def _check_final_turn(ledger, entry_name, generation, run_name):
    """Cover the gap between reserving the final agent and saving its name in the queue."""
    if ledger.db.execute("""SELECT 1 FROM commands WHERE kind='ContinueRun'
            AND state IN ('launching','launch_unknown','started','completed')
            AND json_extract(payload,'$.phase')='final' AND json_extract(payload,'$.entry')=?
            AND json_extract(payload,'$.memberGeneration')=? AND json_extract(payload,'$.run')!=? LIMIT 1""",
            (entry_name, generation, run_name)).fetchone():
        raise WriterError("the final review already owns this handover")


def cancel_pending_final(authority, run, entry):
    """Retire only this unreserved final ticket. A concurrent reservation needs reconciliation."""
    with authority.lock(), authority.ledger() as ledger, ledger.transaction():
        cmd = ledger.command(ledger.selected("run/" + run.name)["command"])
        if not cmd:
            return True
        payload = cmd["payload"]
        if (payload.get("entry") != entry["name"] or payload.get("phase") != "final"
                or payload.get("memberGeneration") != (entry.get("generation") or 0)):
            return False
        if cmd["state"] == "cancelled":
            return True
        if cmd["state"] not in ("recorded", "preparing"):
            return False
        answer = {"state": "cancelled", "run": run.name, "reason": "final review could not start"}
        ledger.answer(cmd["id"], "cancelled", answer)
        ledger.cover_command(cmd["id"], "launch", answer)
        return True


def final_completion(authority, run, entry, *, allow_failure=False):
    """Return the final controller's exact clean head. No later commit may ride on its completion."""
    data = run.read()
    generation = entry.get("generation") or 0
    with authority.ledger() as ledger:
        cmd = ledger.command(ledger.selected("run/" + run.name)["command"])
        payload, end = (cmd["payload"], cmd["answer"] or {}) if cmd else ({}, {})
        selected = payload.get("review") or {}
        if (not cmd or cmd["state"] != "completed" or data.get("launchIntent") != cmd["id"]
                or (entry.get("runs") or {}).get("final") != run.name or data.get("landed")
                or payload.get("phase") != "final" or payload.get("entry") != entry["name"]
                or payload.get("memberGeneration") != generation or end.get("id") != data.get("endedLegReceipt")
                or not end.get("finalHead") or end.get("finalHead") != (data.get("loop") or {}).get("finalHead")
                or end.get("finalDirty") != (data.get("loop") or {}).get("finalDirty")):
            raise WriterError("final review needs a completion from its selected controller")
        if not allow_failure and (end.get("outcome") != "clean" or end.get("status") != 0 or end.get("finalDirty")):
            raise WriterError("final review did not finish cleanly")
        origin = _final_origin(ledger, run, entry, data.get("workspace"), generation, payload.get("brief"),
                               (data.get("queue") or {}).get("finalReview") or {}, completing=True)
        if (data.get("session") != origin["session"] or any(selected.get(k) != v for k, v in origin.items())):
            raise WriterError("the final review session or its predecessor changed")
    head = full_sha(end["finalHead"])
    folder = run_common.workspaces(run.root).get(selected["workspace"])
    if not folder or run.running():
        raise WriterError("final review needs its stopped workspace")
    check_review_workspace(authority, folder, {"base": selected["head"], "head": head})
    return head


def check_review_workspace(authority, folder, selection):
    # Snapshot before reading @- so an intervening edit or a second parent cannot slip through.
    dirty = run_common.jj(folder, "diff", "--name-only")
    if dirty.returncode or dirty.stdout.strip():
        raise WriterError("review needs a clean, readable domain workspace")
    if (run_common.working_parents(folder) != [selection["head"]]
            or not authority.ancestor(selection["base"], selection["head"])):
        raise WriterError("review workspace changed since the domain head was selected")


def _out_of_turn(data, entry, run, phase):
    """A brief that was moved back waits for its turn before it reuses the shared checkout."""
    if phase == "domain" and entry and (restart := (entry.get("intake") or {}).get("domainRestart")):
        if run.name != restart["run"]:
            return "this domain was replaced by a fresh queue run"
    if entry and run.name in (entry.get("runs") or {}).values():
        return queue_order.waits(data, entry)


def register(authority, services, run, args, *, extra=None, generation=None, dependency=None):
    """The command that starts the next leg of RUN, or the refusal."""
    record = run.read()
    data = queue_state.read(run.root)
    supplied = getattr(args, "queue_record", None)
    queue = json.loads(supplied) if supplied else record.get("queue") or {}
    given = {k: getattr(args, k, None) for k in ("workspace", "leg_id", "start_revision", "session")}
    looked = launch_look.look(authority, None, run, data, record=record, queue=queue if supplied else None,
                              step="select", generation=generation, dependency=dependency, **given)
    with launch_look.kept(run, looked) as answer:
        command = _register(authority, services, run, args, record, data, queue, extra=extra, generation=generation, dependency=dependency)
        answer.update(command=command["id"], state=command["state"])
    return command


def _register(authority, services, run, args, record, data, queue, *, extra, generation, dependency):
    if (record.get("queue") or {}).get("phase") == "final" and record.get("session") and queue != record["queue"]:
        raise WriterError("the final review must keep its original handover")
    entry = next((row for row in data.get("entries", []) if row.get("name") == queue.get("entry")), {})
    stopped = dead_letter.start_refusal(data, run.name, getattr(args, "session", None) or record.get("session"), queue,
                                        (extra or {}).get("review") or record.get("review"), getattr(args, "workspace", None) or record.get("workspace"))
    if why := stopped or _out_of_turn(data, entry, run, queue.get("phase")):
        raise WriterError(why)
    final = queue.get("phase") == "final"
    if final and not entry:
        raise WriterError("a final review needs the active brief")
    member_generation = (
        generation
        if generation is not None
        else entry.get("generation") or 0
    )
    aggregate = "run/" + identifier(run.name)
    approved = brief_at(authority, run.root, entry, member_generation) if entry else None
    workspace = getattr(args, "workspace", None) or record.get("workspace")
    from factory.briefs import early_setup
    preparation = queue.get("earlySetup")
    if preparation or early_setup.is_workspace(workspace):
        if queue.get("phase") != "setup" or not workspace:
            raise WriterError("invalid advance setup phase")
        if why := early_setup.launch_refusal(run.root, data, entry, run.name, preparation, workspace):
            raise WriterError(why)
    review = None
    reusable_qual = None
    returning = queue.get("phase") == "domain" and queue_order.suspended(entry, record)
    always_private_continue = (
        not returning and queue.get("phase") not in ("review", "final")
        and bool(record.get("session"))
        and not record.get("landed")
        and bool(record.get("startRevision"))
        and (
            bool(preparation)
            or (
                queue.get("phase") == "domain"
                and (
                    bool(queue.get("watcherLanding"))
                    or (
                        bool(entry)
                        and queue_state.effective(data, entry).get("review", "none") != "none"
                    )
                )
            )
        )
    )
    private_continue = always_private_continue
    if (
        not returning and not private_continue
        and queue.get("phase") not in ("review", "final")
        and bool(record.get("session"))
        and not record.get("landed")
        and bool(record.get("startRevision"))
        and bool(workspace)
        and not getattr(args, "start_revision", None)
    ):
        folder = run_common.workspaces(run.root).get(workspace)
        if folder and folder.is_dir():
            parents = run_common.working_parents(folder)
            tip = authority.ref(LINE)
            if (
                len(parents) == 1
                and authority.ancestor(record["startRevision"], parents[0])
                and not authority.ancestor(parents[0], tip)
            ):
                private_continue = True
    private_head = None
    last_pending = None
    with authority.ledger() as ledger:
        if queue.get("phase") in ("review", "final") and queue.get("entry"):
            if final:
                meta = queue.get("finalReview") or {}
                review = _final_origin(ledger, run, entry, workspace, member_generation, approved, meta)
                if ((record.get("session") or getattr(args, "session", None)) != review["session"]
                        or not queue.get("watcherLanding")):
                    raise WriterError("final review must resume the original domain session")
                if (not authority.ancestor(meta["base"], review["reviewStart"])
                        or not authority.ancestor(review["reviewStart"], full_sha(meta.get("head")))):
                    raise WriterError("the final review lost the original review range")
            else:
                meta = (extra or {}).get("review") or record.get("review") or {}
                review = review_origin(ledger, run.root, entry, meta.get("domainRun"), workspace,
                                       member_generation, approved)
                if amendment := entry.get("intake", {}).get("reviewAmendment"):
                    if not amendment.get("commit") or amendment["request"] != queue.get("reviewAmendment"):
                        raise WriterError("the review settings changed before launch")
                    review["amendment"] = amendment["request"]
                review["initialHead"] = full_sha(meta.get("head"))
                if meta.get("base") != review["base"]:
                    raise WriterError("review range must start at the authorized domain base")
            head = full_sha(meta.get("head"))
            if not final and record.get("session"):  # a later leg may include the reviewer's own fixes
                folder = run_common.workspaces(run.root).get(workspace)
                parents = run_common.working_parents(folder) if folder else []
                if len(parents) != 1 or not authority.ancestor(head, parents[0]):
                    raise WriterError("continued review lost its original head. Restore the selected review "
                                      f"commit {head} as an ancestor of the fixes or request a fresh review")
                head = parents[0]
            if not authority.ancestor(review["base"], head) or authority.ancestor(head, authority.ref(LINE)):
                raise WriterError("review needs unlanded work descended from the domain base")
            review["head"] = head
            domain_cmd = ledger.command(ledger.selected("run/" + review["domain"])["command"])
            cand_qual = domain_cmd["payload"].get("qualification")
            if (
                isinstance(cand_qual, dict)
                and cand_qual.get("parent") == review["base"]
                and cand_qual.get("generation") == member_generation
                and not cand_qual.get("visitedBindings")
                and not cand_qual.get("legacyLinks")
            ):
                reusable_qual = cand_qual
        active = ledger.selected(aggregate)
        control = ledger.selected("run-control/" + run.name)["generation"]
        selected = ledger.selected("parent/" + run.name)
        pin = ledger.command(selected["command"])["payload"] if selected["command"] else {}
        parent = (
            (review and review["base"])
            or getattr(args, "start_revision", None)
            or entry.get("selectedParent")
            or (pin.get("parent") if str(pin.get("memberGeneration")) == str(member_generation) else None)
            or (record.get("startRevision") if private_continue else None)
            or authority.ref(LINE)
        )
        if private_continue:
            folder = run_common.workspaces(run.root).get(workspace) if workspace else None
            if not folder or not folder.is_dir():
                raise WriterError("continued private workspace is missing")
            parents = run_common.working_parents(folder)
            if len(parents) != 1:
                raise WriterError("continued private workspace must have a single parent")
            if authority.ancestor(parent, parents[0]):
                private_head = parents[0]
            elif not getattr(args, "start_revision", None) and not authority.ancestor(parents[0], parent):
                raise WriterError("continued private workspace lost its original parent")
        if active["command"]:
            last = ledger.command(active["command"])
            if (
                reusable_qual is None
                and private_continue
                and last["state"] == "completed"
                and last["payload"].get("parent") == parent
                and last["payload"].get("memberGeneration") == member_generation
            ):
                cand_qual = last["payload"].get("qualification")
                if (
                    isinstance(cand_qual, dict)
                    and not cand_qual.get("visitedBindings")
                    and not cand_qual.get("legacyLinks")
                ):
                    reusable_qual = cand_qual
            if (
                getattr(args, "leg_id", None) == last["payload"]["leg"]
                and last["payload"]["memberGeneration"] == member_generation
            ):
                if last["payload"].get("review") != review:
                    raise WriterError("leg ID already names a different review selection")
                if last["payload"].get("privateHead") != private_head:
                    raise WriterError("leg ID already names a different private continuation head")
                if getattr(args, "start_revision", None) and args.start_revision != last["payload"]["parent"]:
                    raise WriterError("leg ID already names a different selected parent")
                return last
            if final and last["state"] == "completed":
                raise WriterError("the domain agent already completed its final pass")
            if last["state"] in ("launching", "launch_unknown", "started"):
                if getattr(args, "leg_id", None):
                    raise WriterError("an existing leg still owns this run's reservation")
                return last
            if last["state"] in ("recorded", "preparing"):
                last_pending = last
    values = {k: v for k, v in vars(args).items() if isinstance(v, (str, int, float, bool)) or v is None}
    inputs = {}
    for field in ("prompt_file", "continue_file"):
        if values.get(field):
            inputs[field] = input_file(authority, Path(values[field]).expanduser().read_bytes()).name
            values[field] = None
    if approved:
        inputs["brief"] = brief_file(authority, approved).name
        values["brief"] = None
    elif values.get("brief"):
        path = Path(values["brief"]).expanduser()
        if not path.is_absolute():
            path = run.root / path
        frozen = input_file(authority, path.read_bytes())
        approved = {"digest": frozen.name}
        inputs["brief"] = frozen.name
        values["brief"] = None
    if run.message.is_file():
        continuation = input_file(authority, run.message.read_bytes()).name
    else:
        continuation = None
    envelope = input_file(
        authority, json.dumps({"args": values, "inputs": inputs, "extra": extra}, sort_keys=True).encode()
    )
    if last_pending is not None:
        same_selection = (
            last_pending["payload"]["memberGeneration"] == member_generation
            and last_pending["payload"].get("parent") == parent
            and last_pending["payload"].get("review") == review
            and last_pending["payload"].get("privateHead") == private_head
            and last_pending["payload"].get("envelope") == envelope.name
            and last_pending["payload"].get("continuation") == continuation
            and (not approved or last_pending["payload"].get("brief") == approved)
            and (not pin or pin["parent"] == last_pending["payload"]["parent"])
        )
        if same_selection and not getattr(args, "leg_id", None):
            return last_pending
    if reusable_qual is not None and authority.ancestor(parent, authority.ref(LINE)):
        proof = reusable_qual
    else:
        proof = parent_check(authority, services, parent, member_generation)
    leg = getattr(args, "leg_id", None) or str(len(record.get("legs") or []) + 1)
    dep = dependency or record.get("endedLegReceipt") or (review and review.get("reviewReceipt", review["receipt"]))
    default_pin = None if getattr(args, "leg_id", None) else [parent, (approved or {}).get("digest")]
    if review and default_pin is not None:
        default_pin.extend([review, active["generation"]])
    if private_head and default_pin is not None:
        default_pin.extend([private_head, active["generation"]])
    if last_pending is not None and default_pin is not None:
        default_pin.extend([envelope.name, continuation, active["generation"]])
    logical = key([authority.baseline()["repository"], run.name, member_generation, leg, dep, control, default_pin])
    payload = {
        "run": run.name,
        "leg": leg,
        "memberGeneration": member_generation,
        "entry": entry.get("name"),
        "dependency": dep,
        "parent": parent,
        "qualification": proof,
        "brief": approved,
        "continuation": continuation,
        "envelope": envelope.name,
        "pollGeneration": writer_polls.ACTIVE_POLL.get(),
        "runControl": control,
        "phase": queue.get("phase"),
        **({"earlySetup": preparation, "workspace": workspace} if preparation else {}),
        **({"review": review} if review else {}),
        **({"privateHead": private_head} if private_head else {}),
    }
    # A second start on a stopped predecessor must not replace its selection during next --finished.
    restart = record.get("session") and queue.get("phase") in ("domain", "review") and entry
    guard = _finish_lock(authority, try_only=True) if restart else contextlib.nullcontext()
    with guard, authority.lock(), authority.ledger() as ledger:
        if current := ledger.command(logical):
            if current["payload"] != payload:
                raise WriterError("leg identity already names different authorized input")
            return current
        # reserve() can win while inputs are frozen. Check ownership under the same lock
        # and cancel the old ticket only in the transaction that installs its successor.
        if last_pending is not None:
            selected = ledger.selected(aggregate)
            current = ledger.command(last_pending["id"])
            if selected != active or current["state"] not in ("recorded", "preparing"):
                raise WriterError("run selection or launch changed during registration. Read the current leg again")
        if restart:
            current = next((row for row in queue_state.read(run.root).get("entries", [])
                            if row["name"] == entry["name"]), {})
            if ((current.get("runs") or {}).get("final")
                    or (current.get("finalNote") or {}).get("status") in ("skipped", "warning", "ok")):
                raise WriterError("the final review already owns this handover")
            _check_final_turn(ledger, entry["name"], member_generation, run.name)
        return ledger.issue(
            authority.baseline()["repository"],
            logical,
            "ContinueRun",
            aggregate,
            payload,
            ["launch"],
            expected=active["generation"],
            supersede=last_pending["id"] if last_pending else None,
        )


def blocked(authority, ledger, run, command, *, seen=None):
    """Why this launch may not go on. Share the queue only if the rule reached it."""
    payload = command["payload"]
    if authority.mode()["mode"] != "active" or ledger.selected(command["aggregate"])["command"] != command["id"]:
        return "run or writer generation superseded"
    if ledger.selected("run-control/" + run.name)["generation"] != payload.get("runControl", 0):
        return "run generation cancelled"
    selected = ledger.selected("parent/" + run.name)
    if selected["command"]:
        pin = ledger.command(selected["command"])["payload"]
        if (pin["parent"], str(pin["memberGeneration"])) != (payload["parent"], str(payload["memberGeneration"])):
            return "member generation or selected parent changed"
    data = queue_state.read(run.root)
    if seen is not None:
        seen["queue"] = data
    entry = next((r for r in data.get("entries", []) if r["name"] == payload.get("entry")), None)
    reviews = {"domainRun": payload["review"].get("domain")} if payload.get("review") else None
    if why := (dead_letter.start_refusal(data, run.name, run.read().get("session"), payload, reviews, None)
               or _out_of_turn(data, entry, run, payload.get("phase"))):
        return why
    if entry and entry.get("state") == "removed":
        return "queue held or prerequisite not met"
    # Recheck the exact preparation, generation, hold and workspace at
    # reservation time. A setup-shaped payload alone grants nothing.
    if ticket := payload.get("earlySetup"):
        from factory.briefs import early_setup
        if payload.get("phase") != "setup" or not payload.get("workspace"):
            return "invalid preparation launch"
        if why := early_setup.launch_refusal(run.root, data, entry, run.name, ticket, payload["workspace"]):
            return why
    elif why := planned_hold.stops(data, entry, payload.get("phase")):
        return "queue held or prerequisite not met" if data.get("hold") else why
    if entry and entry.get("intake", {}).get("pending"):
        return "brief admission still needs the matching commit receipt"
    if payload.get("entry") and (not entry or (entry.get("generation") or 0) != payload["memberGeneration"]):
        return "stale member generation"
    if payload.get("entry") and payload.get("phase") in ("review", "final"):
        review = payload.get("review")
        if not review:
            return "legacy review ticket needs a new domain selection"
        try:
            if payload["phase"] == "final":
                origin = _final_origin(ledger, run, entry, review["workspace"], payload["memberGeneration"],
                                       payload.get("brief"), review.get("finalReview") or {})
            else:
                origin = review_origin(ledger, run.root, entry, review["domain"], review["workspace"],
                                       payload["memberGeneration"], payload.get("brief"))
                if (entry.get("intake", {}).get("reviewAmendment", {}).get("request")
                        != review.get("amendment")):
                    return "the confirmed review settings changed"
        except WriterError as exc:
            return str(exc)
        if (any(review[k] != v for k, v in origin.items())
                or (entry.get("runs") or {}).get(payload["phase"]) not in (None, run.name)
                or authority.ancestor(review["head"], authority.ref(LINE))):
            return "review selection superseded or already landed"
    if entry and entry.get("selectedParent") and entry["selectedParent"] != payload["parent"]:
        return "selected parent changed"
    if (
        entry
        and entry.get("approvedBrief")
        and entry["approvedBrief"]["digest"] != (payload.get("brief") or {}).get("digest")
    ):
        return "an unstarted brief generation has been replaced"
    if entry:
        selected_brief = ledger.selected("brief/" + entry["name"])["command"]
        if selected_brief and ledger.command(selected_brief)["payload"]["digest"] != (payload.get("brief") or {}).get(
            "digest"
        ):
            return "the approved brief generation has been replaced"
    if (run.read().get("signIn") or run.read().get("stopAsked")) and payload.get("pollGeneration") is not None:
        return "run stopped or awaiting sign-in"
    if payload.get("pollGeneration") is not None:
        mode = writer_polls.mode(ledger)
        if mode["authority"] != "armed" or mode["generation"] != payload["pollGeneration"]:
            return "ordinary polling was stopped"
    if (
        payload.get("dependency")
        and not ledger.db.execute("SELECT 1 FROM events WHERE id=?", (payload["dependency"],)).fetchone()
    ):
        return "missing durable predecessor receipt"
    return None


def reserve(authority, run, command, folder=None):
    """The last check before the agent starts, and its place on the machine. Under the writer's lock."""
    with authority.lock(), authority.ledger() as ledger, ledger.transaction():
        current = ledger.command(command["id"])
        if current["state"] not in ("recorded", "preparing"):
            looked = {"asked": {"step": "reserve", "command": command["id"]}, "state": current["state"]}
            with launch_look.kept(run, looked) as answer:
                answer["reserved"] = False
            return False
        seen = {}
        reason = blocked(authority, ledger, run, current, seen=seen)
        looked = launch_look.look(authority, ledger, run, seen.get("queue"), folder=folder, step="reserve", command=command["id"])
        with launch_look.kept(run, looked) as answer:
            if reason:
                raise WriterError(reason)
            answer["reserved"] = _reserve(authority, ledger, run, command, folder, current, looked)
        return answer["reserved"]


def _reserve(authority, ledger, run, command, folder, current, looked):
    if review := current["payload"].get("review"):
        if current["payload"]["phase"] == "final":
            _check_final_turn(ledger, current["payload"]["entry"],
                              current["payload"]["memberGeneration"], run.name)
        if not folder or run_common.workspaces(run.root).get(review["workspace"]) != folder:
            raise WriterError("review workspace no longer matches the launch ticket")
        check_review_workspace(authority, folder, review)
    elif private_head := current["payload"].get("privateHead"):
        if not folder:
            raise WriterError("private continuation requires its workspace")
        parents = run_common.working_parents(folder)
        if parents != [private_head] or not authority.ancestor(current["payload"]["parent"], private_head):
            raise WriterError("prepared private workspace head changed at launch authorization")
    elif folder is not None:
        parents = run_common.working_parents(folder)
        expected = current["payload"]["parent"]
        if current["payload"].get("phase") == "review":
            if not parents or not authority.ancestor(expected, parents[0]):
                raise WriterError("prepared review workspace does not descend from authorized parent")
        elif parents != [expected]:
            raise WriterError("prepared workspace parent changed at launch authorization")
    payload = current["payload"]
    if payload.get("entry") and payload.get("brief"):
        selected = ledger.selected("brief/" + payload["entry"])
        approval = ledger.command(selected["command"])
        if (approval and approval["kind"] == "ApproveBriefGeneration" and approval["state"] == "recorded"
                and approval["payload"] == payload["brief"]):
            # Older imports left the selection recorded. This reservation consumes it.
            ledger.answer(approval["id"], "completed", {"state": "selected", **selected})
    if payload.get("entry") and payload.get("phase") in ("domain", "setup"):
        from factory.briefs import machine_budget

        budget = {}
        reason = machine_budget.HostBudget(run.root).reserve(run.name, payload["phase"], seen=budget)
        if looked:
            looked["budget"] = budget
        if reason:
            raise WriterError("capacity unavailable: " + str(reason))
    ledger.answer(
        command["id"], "launching", {"reservation": command["id"], "parent": command["payload"]["parent"]}
    )
    ledger.fact(
        authority.baseline()["repository"],
        "LaunchAgentLeg",
        command["aggregate"],
        command["id"],
        {
            "run": run.name,
            "leg": command["payload"]["leg"],
            "reservation": command["id"],
            "parent": command["payload"]["parent"],
        },
    )
    return True


def started(authority, run, identity, pid):
    with authority.ledger() as ledger, ledger.transaction():
        cmd = ledger.command(identity)
        if cmd["state"] == "started" and cmd["answer"].get("pid") != pid:
            raise WriterError("another controller already owns this leg")
        if cmd["state"] in ("started", "completed"):
            return cmd["answer"]
        if cmd["state"] not in ("launching", "launch_unknown") or cmd["payload"]["run"] != run.name:
            raise WriterError("controller does not match a reserved launch")
        answer = {
            "run": run.name,
            "leg": cmd["payload"]["leg"],
            "pid": pid,
            "parent": cmd["payload"]["parent"],
            "reservation": identity,
            "state": "started",
        }
        ledger.fact(authority.baseline()["repository"], "AgentLegStarted", cmd["aggregate"], identity, answer)
        ledger.answer(identity, "started", answer)
        # Direct and late controller acknowledgements can arrive after a worker lost its lease.
        ledger.cover_command(identity, "launch", answer)
        return answer


def ended(authority, run, identity, code):
    with authority.ledger() as ledger, ledger.transaction():
        cmd = ledger.command(identity)
        if not cmd or cmd["aggregate"] != "run/" + run.name or cmd["payload"].get("run") != run.name:
            raise WriterError("unmatched controller completion")
        if cmd["state"] == "completed":
            # The budget is indexed by run name. A later leg may already own that slot.
            if ledger.selected(cmd["aggregate"])["command"] == identity:
                release_host_budget(run.root, run.name)
            return cmd["answer"]
        if cmd["state"] != "started" or ledger.selected(cmd["aggregate"])["command"] != identity:
            raise WriterError("unmatched controller completion")
        try:
            data, known = run.read(strict=True), True
        except run_common.Problem:  # nobody can say whether it was stopped, so the leg doesn't count as clean
            data, known = {}, False
        if cmd["payload"].get("phase") == "final":
            # A completed leg is immutable and cannot be restarted. Leave an unobserved
            # head recoverable by stop(), which can attest only the clean input head.
            loop = data.get("loop") or {}
            if data.get("launchIntent") != identity or not loop.get("ended") or not loop.get("finalHead"):
                raise WriterError(f"final review lacks its exit snapshot. Once the controller has exited, "
                                  f"preserve any later work and reconcile with single_run.py stop {run.name}")
            full_sha(loop["finalHead"])
        outcome = (
            "stopped"
            if data.get("stopAsked")
            else "sign-in"
            if data.get("signIn")
            else "clean"
            if code == 0 and known
            else "failed"
        )
        receipt = ledger.fact(
            authority.baseline()["repository"],
            "AgentLegEnded",
            cmd["aggregate"],
            identity,
            {
                "run": run.name,
                "leg": cmd["payload"]["leg"],
                "outcome": outcome,
                "status": code,
                **({k: data["loop"][k] for k in ("finalHead", "finalDirty") if k in (data.get("loop") or {})}
                   if cmd["payload"].get("phase") == "final" else {}),
                "memberGeneration": cmd["payload"]["memberGeneration"],
                "pollGeneration": writer_polls.mode(ledger)["generation"],
            },
            ["wake-queue"],
        )
        ledger.answer(identity, "completed", receipt)
        ledger.cover_command(identity, "launch", {"state": "completed", "receipt": receipt["id"]})
        writer_polls.from_end(authority, receipt, ledger=ledger)
        # reserve takes this same ledger transaction before acquiring capacity.
        release_host_budget(run.root, run.name)
    try:
        run.update(endedLegReceipt=receipt["id"])
    except run_common.Problem as exc:  # the leg has ended all the same, and `stop` adds the receipt later
        print(f"writer_runs.py: {exc}", file=sys.stderr)
    return receipt


def reconcile_finished_capacity(authority, run):
    """Repair a missed budget release when an older controller stopped during
    a rollout. Require that same leg's completion, even on a repeated wait.
    """
    intent = run.read().get("launchIntent")
    if not intent or run.running() or _loop_lock_held(run):
        return
    with authority.ledger() as ledger, ledger.transaction():
        if ledger.selected("run/" + run.name)["command"] != intent:
            return
        cmd = ledger.command(intent)
        if (not cmd or cmd["state"] != "completed" or cmd["kind"] != "ContinueRun"
                or cmd["aggregate"] != "run/" + run.name or cmd["payload"].get("run") != run.name):
            return
        receipt = cmd["answer"] or {}
        if (receipt.get("kind") == "AgentLegEnded" and receipt.get("cause") == intent
                and receipt.get("run") == run.name and not _live_controller_pid(run, cmd)):
            release_host_budget(run.root, run.name)


def _loop_lock_held(run):
    lock_path = run.dir / "lock"
    if not lock_path.exists():
        return False
    try:
        with lock_path.open("a") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(handle, fcntl.LOCK_UN)
            return False
    except OSError:
        return True


def _live_controller_pid(run, cmd):
    observation = run.read()
    loop = observation.get("loop") or {}
    pid = loop.get("pid")
    if loop.get("processIdentity"):
        if loop.get("launchIntent") == cmd["id"] and loop["processIdentity"] == process_identity(pid):
            return pid
        return None  # Never confirm a reused PID through the legacy fallback.
    if run.running() and observation.get("launchIntent") == cmd["id"]:
        return pid
    return None


def _started_leg_alive(run, cmd):
    observation = run.read()
    loop = observation.get("loop") or {}
    if loop.get("launchIntent") == cmd["id"] and loop.get("processIdentity"):
        return not loop.get("ended") and loop["processIdentity"] == process_identity(loop.get("pid"))
    if run.running():
        return True
    if loop.get("ended"):
        return False
    pid = (cmd.get("answer") or {}).get("pid")
    return bool(isinstance(pid, int) and pid > 0 and run_common.alive(pid))


def confirmed_stop(authority, run, entry, *, ledger=None):
    """Require the selected leg's explicit interruption, its durable end and an idle controller."""
    data = run.read()
    intent, loop = data.get("launchIntent"), data.get("loop") or {}
    stop, leg = data.get("stopAsked") or {}, len(data.get("legs") or [])
    generation = entry.get("generation") or 0
    if (not intent or not leg or not stop.get("now") or stop.get("leg") != leg
            or loop.get("launchIntent") != intent or not loop.get("ended") or loop.get("status") != 130
            or not data.get("endedLegReceipt") or data.get("memberGeneration") != generation
            or run.running() or _loop_lock_held(run)):
        return False
    with (contextlib.nullcontext(ledger) if ledger is not None else authority.ledger()) as ledger:
        if ledger.selected("run/" + run.name)["command"] != intent:
            return False
        command = ledger.command(intent)
    if not command or command["kind"] != "ContinueRun" or command["state"] != "completed":
        return False
    payload, end = command["payload"], command["answer"] or {}
    return (payload.get("phase") == "domain" and payload.get("entry") == entry["name"]
            and payload.get("run") == end.get("run") == run.name
            and payload.get("parent") == data.get("startRevision")
            and payload.get("memberGeneration") == end.get("memberGeneration") == generation
            and payload.get("leg") == end.get("leg") == str(leg)
            and end.get("kind") == "AgentLegEnded" and end.get("cause") == intent
            and end.get("id") == data["endedLegReceipt"] and end.get("outcome") == "stopped"
            and end.get("status") == 130 and not _live_controller_pid(run, command))


def reconcile_domain(authority, run, entry):
    """Only a stopped controller with matching durable identity can supply a missing end."""
    data = run.read()
    with authority.ledger() as ledger:
        current = ledger.selected("run/" + run.name)["command"]
        cmd = ledger.command(current) if current else None
    if not cmd or cmd["state"] != "started":
        return
    payload, loop = cmd["payload"], data.get("loop") or {}
    pid = loop.get("pid")
    if (data.get("launchIntent") != current or loop.get("launchIntent") != current
            or not loop.get("processIdentity") or not isinstance(pid, int) or pid <= 0
            or (cmd["answer"] or {}).get("pid") != pid or payload.get("run") != run.name
            or payload.get("phase") != "domain" or payload.get("entry") != entry["name"]
            or payload.get("memberGeneration") != (entry.get("generation") or 0)):
        raise WriterError("domain controller identity is uncertain. Reconcile the domain run before review")
    if stop(authority, run, expected_dead=(current, loop)) != "completed":
        raise WriterError("domain controller is still active or its identity changed before review")


def _recover_final_exit(authority, run, cmd, loop):
    """A reconciled dead controller can vouch only for the clean head it received."""
    from factory.briefs import conductor

    choice = cmd["payload"]["review"]
    folder = run_common.workspaces(run.root).get(choice["workspace"])
    data = run.read()
    if (not folder or folder.resolve() != run.folder.resolve() or data.get("launchIntent") != cmd["id"]
            or loop.get("launchIntent") != cmd["id"]):
        raise WriterError("confirm the dead final controller and its workspace before recovery")
    try:
        check_review_workspace(authority, folder, choice)
    except WriterError as exc:
        raise WriterError(f"preserve later work and recover the clean reviewed head {choice['head']} "
                          "before reconciling the interrupted final pass") from exc
    ended = loop.get("ended") or conductor.now()
    legs = list(data.get("legs") or [])
    if legs:
        legs[-1] = {**legs[-1], "ended": ended, "status": 137}
    run.update(loop={**loop, "ended": ended, "status": 137, "finalHead": choice["head"]}, legs=legs)


def stop(authority, run, *, expected_dead=None, expected_launch=None):
    aggregate = "run/" + identifier(run.name)
    folder = authority.directory / "run-locks"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    action = None
    reconciled = None
    with (folder / key(aggregate)).open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with authority.lock(), authority.ledger() as ledger:
            current = ledger.selected(aggregate)
            if expected_launch is not None and current["command"] != expected_launch:
                raise WriterError("the launch changed before the stop could be sent")
            if not current["command"]:
                return None
            cmd = ledger.command(current["command"])
            if expected_dead:
                identity, observed = expected_dead
                data = run.read()
                if (cmd["id"] != identity or data.get("launchIntent") != identity
                        or cmd["state"] not in ("started", "completed")
                        or data.get("loop") != observed or _loop_lock_held(run)
                        or process_identity(observed["pid"]) == observed["processIdentity"]
                        or run_common.alive(observed["pid"])):
                    return None
            else:
                ledger.issue(
                    authority.baseline()["repository"],
                    key(["cancel", cmd["id"]]),
                    "CancelRunGeneration",
                    "run-control/" + run.name,
                    {"run": run.name, "leg": cmd["id"]},
                    [],
                    immediate=True,
                )
            # Serialize cancellation with the child recording AgentLegStarted. A delayed child
            # must either own this leg or see its cancellation before it starts any work.
            with ledger.transaction():
                cmd = ledger.command(current["command"])
                if cmd["state"] in ("launching", "launch_unknown"):
                    if pid := _live_controller_pid(run, cmd):
                        action = ("started", cmd["id"], pid)
                    elif not _loop_lock_held(run) and not run.running():
                        cmd = ledger.answer(cmd["id"], "cancelled", {
                            "state": "cancelled", "run": run.name, "reconciled": "stop"})
                elif cmd["state"] in ("recorded", "preparing"):
                    cmd = ledger.answer(cmd["id"], "cancelled", {"state": "cancelled", "run": run.name})
            if cmd["state"] == "cancelled":
                ledger.cover_command(cmd["id"], "launch", cmd["answer"])
                # _start writes a provisional session before spawning. Preserve the attempt,
                # but a cancelled first launch must still allow either a fresh review or a waiver.
                data = run.read()
                if (cmd["payload"].get("review") and data.get("launchIntent") == cmd["id"]
                        and data.get("session") and not data.get("endedLegReceipt")):
                    legs = list(data.get("legs") or [])
                    if legs:
                        legs[-1] = {**legs[-1], "cancelledLaunch": cmd["id"], "session": data["session"]}
                    run.update(session=None, loop=None, legs=legs)
                reconciled = "cancelled"
            elif cmd["state"] == "completed":
                # A crash after the ledger transaction can leave watch.json one receipt behind.
                data = run.read()
                if data.get("launchIntent") == cmd["id"] and data.get("endedLegReceipt") != cmd["answer"]["id"]:
                    run.update(endedLegReceipt=cmd["answer"]["id"])
                reconciled = "completed"
            elif cmd["state"] == "started":
                if not _started_leg_alive(run, cmd) and not _loop_lock_held(run):
                    loop = run.read().get("loop") or {}
                    code = (
                        loop["status"]
                        if isinstance(loop.get("status"), int)
                        else loop["exit"]
                        if isinstance(loop.get("exit"), int)
                        else 137
                    )
                    action = ("ended", cmd["id"], code)
            if reconciled in ("cancelled", "completed"):
                release_host_budget(run.root, run.name)
        if action and action[0] == "started":
            started(authority, run, action[1], action[2])
            return "started"
        if action and action[0] == "ended":
            code = action[2]
            if cmd["payload"].get("phase") == "final" and not loop.get("finalHead"):
                _recover_final_exit(authority, run, cmd, loop)
                code = 137
            ended(authority, run, action[1], code)
            return "completed"
    return reconciled


def select_parent(services, authority, run, generation, parent):
    proof = parent_check(authority, services, parent, generation)
    aggregate = "parent/" + identifier(run)
    with authority.lock(), authority.ledger() as ledger:
        current = ledger.selected(aggregate)
        payload = {"run": run, "parent": parent, "memberGeneration": generation, "proof": proof}
        if current["command"] and ledger.command(current["command"])["payload"] == payload:
            return ledger.command(current["command"])
        return ledger.issue(
            authority.baseline()["repository"],
            key([aggregate, current["generation"], payload]),
            "SelectEligibleParent",
            aggregate,
            payload,
            [],
            immediate=True,
            expected=current["generation"],
        )


def drive_inline(services, authority, command):
    """Claim just this launch. Preserve the controller's CLI response and exception types."""
    from factory.landing import writer_effects

    event = key([authority.baseline()["repository"], command["kind"], command["id"]])
    with authority.ledger() as ledger:
        ledger.retry(event, "launch")
    errors = []

    def launch(_):
        try:
            return drive(services, authority, command)
        except Exception as exc:
            errors.append(exc)
            raise

    rows = writer_effects.work(authority, "launch", launch, event=event)
    if errors:
        raise errors[0]
    if rows and rows[0]["state"] in ("done", "blocked"):
        return rows[0]["result"]
    with authority.ledger() as ledger:
        recorded = ledger.lookup(event=event, consumer="launch", deliveries=True)
        if recorded and recorded[0]["state"] == "done":
            return recorded[0]["detail"]
    raise WriterError("launch awaits its delivery receipt for " + command["id"])


def drive(services, authority, command):
    folder = authority.directory / "run-locks"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (folder / key(command["aggregate"])).open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return _drive(services, authority, command)


def process_identity(pid):
    try:
        if not isinstance(pid, int) or pid <= 0:
            return None
        raw = Path(f"/proc/{pid}/stat").read_text()
        ticks = int(raw[raw.rfind(")") + 1 :].split()[19])
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        return {"boot": boot, "startTicks": ticks}
    except (OSError, ValueError, IndexError):
        return None


def _drive(services, authority, command):
    from factory.briefs import single_run

    run = single_run.Run(authority.root, command["payload"]["run"])
    with authority.ledger() as ledger:
        current = ledger.command(command["id"])
        if current["state"] in ("started", "completed", "cancelled"):
            answer = current["answer"]
            if answer.get("controllerReply"):
                raw = (authority.directory / "run-inputs" / answer["controllerReply"]).read_bytes()
                if hashlib.sha256(raw).hexdigest() != answer["controllerReply"]:
                    raise WriterError("controller reply differs from its receipt")
                return json.loads(raw)
            return answer
        if current["state"] in ("launching", "launch_unknown"):
            observation = run.read()
            loop = observation.get("loop") or {}
            if (
                loop.get("launchIntent") == command["id"]
                and loop.get("processIdentity")
                and loop["processIdentity"] == process_identity(loop.get("pid"))
            ):
                return started(authority, run, command["id"], loop["pid"])
            answer = {"run": run.name, "state": "launch_unknown", "reservation": command["id"]}
            ledger.answer(command["id"], "launch_unknown", answer)
            return answer
        seen = {}
        reason = blocked(authority, ledger, run, current, seen=seen)
        looked = launch_look.look(authority, ledger, run, seen.get("queue"), step="drive", command=command["id"])
        with launch_look.kept(run, looked) as answer:
            if reason:
                raise WriterError(reason)
            answer["allowed"] = True
    path = authority.directory / "run-inputs" / command["payload"]["envelope"]
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != path.name:
        raise WriterError("retained launch input changed")
    data = json.loads(raw)
    for field in ("prompt_file", "continue_file", "brief"):
        digest = data.get("inputs", {}).get(field)
        if not digest and data["args"].get(field):
            # The first command format kept an absolute path under its host's dedicated input directory.
            path = Path(data["args"][field])
            if path.parent.name != "run-inputs":
                raise WriterError("unrecognized retained input location")
            digest = path.name
        if digest:
            data["args"][field] = str(retained_input(authority, digest))
    # A run that never started has no record yet. What it would start with is in this input.
    asked, extra = data["args"], data.get("extra") or {}
    if why := dead_letter.start_refusal(seen.get("queue") or {}, run.name, asked.get("session") or run.read().get("session"), command["payload"],
                                        extra.get("review"), asked.get("workspace")):
        raise WriterError(why)
    args = argparse.Namespace(**data["args"])
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = single_run._start(run, args, data.get("extra"), ticket=(authority, command))
    if code:
        raise WriterError("controller refused to start the recorded leg")
    with authority.ledger() as ledger, ledger.transaction():
        settled = ledger.command(command["id"])
        if settled["state"] == "started":
            try:
                reply = json.loads(out.getvalue())
            except ValueError:
                reply = settled["answer"]
            stored = input_file(authority, json.dumps(reply, sort_keys=True).encode()).name
            ledger.answer(command["id"], "started", {**settled["answer"], "controllerReply": stored})
            return reply
        if settled["answer"] is None:
            raise WriterError("no matching controller acknowledgement")
        return settled["answer"]


@contextlib.contextmanager
def _finish_lock(authority, *, try_only=False):
    directory = authority.directory / "run-locks"
    directory.mkdir(parents=True, mode=0o700, exist_ok=True)
    name = key(["finish", "queue"])  # bare, entry and run spellings share one serialization point
    with (directory / name).open("ab") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | (fcntl.LOCK_NB if try_only else 0))
        except BlockingIOError:
            raise WriterError("a queue handover is in progress. Check its result before restarting") from None
        yield


def finish(authority, root, finished, advance, *, carry=None):
    with _finish_lock(authority):
        return _finish(authority, root, finished, advance, carry)


def _finish(authority, root, finished, advance, carry=None):
    from factory.briefs import brief_queue

    repo = authority.baseline()["repository"]
    data = queue_state.read(root)
    if carry:
        run, generation = carry["run"], carry["memberGeneration"]
    else:
        named = finished if isinstance(finished, str) else None
        entries = data.get("entries", [])
        if named:
            matching = [e for e in entries if named == e["name"] or named in (e.get("runs") or {}).values()]
        else:
            matching = [e for e in queue_order.turns(data) if (active := (e.get("runs") or {}).get(e.get("state")))
                        and brief_queue.run_state(root, active) == "stopped"]
            if not matching:
                with authority.ledger() as ledger:
                    pending = ledger.db.execute("""SELECT payload FROM commands
                        WHERE kind='FinishRun' AND state='recorded' AND json_extract(answer,'$.journalPending')=1""").fetchall()
                if len(pending) == 1:
                    owed = json.loads(pending[0][0])
                    named = owed["run"]
                    matching = [e for e in entries if e.get("state") == "done"
                                and (e.get("generation") or 0) == owed["memberGeneration"]
                                and named in (e.get("runs") or {}).values()]
        if len(matching) != 1:
            raise run_common.Problem("a finish needs one stopped run. Name it with next --finished RUN")
        member, = matching
        runs = member.get("runs") or {}
        active = runs.get(member.get("state"))
        # A domain run normally has the brief's name. Its retry must find its original receipt
        # even when the review or final controller now has the turn.
        run = named if named and named in runs.values() else (
            active or runs.get("final") or runs.get("review") or runs.get("domain") or named
        )
        if not run:
            raise run_common.Problem("the entry has no active run to finish")
        generation = member.get("generation", 0)
    with authority.ledger() as ledger:
        leg = ledger.selected("run/" + run)["command"]
        identity = key([repo, "finish", run, str(generation), leg])
        selection = {"run": run, "memberGeneration": generation, "leg": leg, "command": identity}
        if carry and (carry != selection or not ledger.command(identity)):
            raise run_common.Problem("handover no longer matches the original finish selection")
        old = ledger.command(identity)
        if old and old["state"] == "completed":
            return {"alreadyFinished": run, "receipt": old["answer"]}
        matches = [
            r
            for r in data.get("entries", [])
            if (run == r.get("name") or run in (r.get("runs") or {}).values())
            and str(r.get("generation", 0)) == str(generation)
        ]
        if len(matches) != 1:
            raise run_common.Problem("the finish does not match one run and member generation")
        entry = matches[0]
        stage = next((s for s, n in (entry.get("runs") or {}).items() if n == run), None)
        command = ledger.issue(
            repo,
            identity,
            "FinishRun",
            "finish/" + run,
            {"run": run, "memberGeneration": generation, "stage": stage, "leg": leg},
            [],
            select=False,
        )
        def complete(row):
            done = row.get("done", ())
            if row.get("state") == "done":
                return True
            if stage == "domain" and (row.get("runs") or {}).get("review") and "review-start" in done:
                return True  # the next finish belongs to the review controller
            if stage == "review" and (row.get("runs") or {}).get("final") and "final-start" in done:
                return True
            if stage in ("domain", "review", "final"):
                return all(name in done for name in ("domain-land", "checkpoint", "cleanup"))
            return bool(stage and stage + "-land" in done)

        if complete(entry) and not carry:
            result = {"alreadyFinished": run}
            # The phase and its durable journal are separate submissions. A
            # crash after saving queue.json can leave the latter uncommitted.
            brief_queue.commit_log(root, result, "Recover the brief queue's handover",
                                   f"Record the outstanding journal after {run} finished.")
        else:
            result = advance(selection)
        new = queue_state.read(root)
        later = next((r for r in new.get("entries", []) if r.get("name") == entry["name"]
                      and str(r.get("generation", 0)) == str(generation)), {})
        progress = {"run": run, "memberGeneration": generation, "stage": stage, "leg": leg,
                    "steps": later.get("done", []), "journalPending": bool(result.get("logNotCommitted"))}
        if (result.get("logNotCommitted") or not (complete(later) or result.get("alreadyFinished")
                or entry["name"] in (result.get("done") or []))):
            with ledger.transaction():
                ledger.answer(command["id"], "recorded", progress)
            return result
        fields = {**progress, "commit": authority.ref(LINE)}
        with ledger.transaction():
            fact = ledger.fact(repo, "RunFinishObserved", "finish/" + run, identity, fields)
            ledger.answer(command["id"], "completed", fact)
            if ledger.selected("run/" + run)["command"] == leg:
                release_host_budget(root, run)
        return {**result, "receipt": fact}


@contextlib.contextmanager
def intake_reservation(authority, entry):
    """Fence the queue save with the same lock as the launch reservation."""
    name = entry["name"]
    with authority.lock(), authority.ledger() as ledger:
        launched = ledger.db.execute(
            """SELECT 1 FROM commands WHERE kind='ContinueRun'
            AND json_extract(payload,'$.entry')=? AND json_extract(payload,'$.memberGeneration')=?
            AND json_extract(payload,'$.earlySetup') IS NULL
            AND state IN ('launching','launch_unknown','started','completed') LIMIT 1""",
            (name, entry.get("generation") or 0),
        ).fetchone()
        if launched:
            raise queue_state.Problem("the approved generation already has a launch reservation")
        if (restart := entry["intake"].get("domainRestart")) and restart["generation"] == (entry["approvedBrief"].get("generation") or 0):
            prior = ledger.selected("run/" + restart["domain"])["command"]
            if (not prior or prior != restart["command"] or ledger.selected("run/" + restart["run"])["command"]
                    or ledger.selected("brief/" + name)["generation"] != restart["approval"]):
                raise queue_state.Problem("the stopped domain selection changed before restart")
        selected = ledger.selected("brief/" + name)
        if selected["command"]:
            prior = ledger.command(selected["command"])["payload"]["digest"]
            if prior != (entry.get("approvedBrief") or {}).get("digest"):
                raise queue_state.Problem("writer selection changed since the preview")
        queue_state.update_entry(entry, intake={**entry["intake"], "selection": selected["generation"]})
        yield


def confirm_intake(authority, root, entry):
    """Reconcile a previous writer selection only after a verified canonical commit."""
    approved = entry.get("approvedBrief")
    if not approved or freeze_entry(authority, root, entry) != approved:
        raise queue_state.Problem("writer bytes disagree with the intake receipt")
    group = "brief/" + entry["name"]
    with authority.lock(), authority.ledger() as ledger:
        selected = ledger.selected(group)
        if selected["command"] and ledger.command(selected["command"])["payload"] == approved:
            return
        if entry["intake"].get("selection") != selected["generation"]:
            raise queue_state.Problem("the brief selection changed during intake")
        ledger.issue(authority.baseline()["repository"], key([group, selected["generation"], approved]),
                     "ApproveBriefGeneration", group, approved, [], immediate=True, expected=selected["generation"])
