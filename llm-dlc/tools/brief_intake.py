"""Interactive brief plans. Only a reviewed plan goes to intake_delivery."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3

import brief_artifacts
import brief_inbox as inbox
import durable_brief as db
import early_setup
import queue_state as state
import queue_settings as settings
from queue_settings import Problem


def parser(sub):
    base = sub.add_parser("intake", help="inspect, review and admit a submission or amendment")
    commands = base.add_subparsers(dest="operation", required=True)
    listing = commands.add_parser("list", help="pending submissions and queue order")
    listing.add_argument("--all", action="store_true", help="include completed and archived entries")
    for action in ("show", "resume"):
        p = commands.add_parser(action, help="inspect a queue entry" if action == "show" else "finish a pending admission")
        p.add_argument("target")
        if action == "show":
            source = p.add_mutually_exclusive_group()
            source.add_argument("--content", action="store_true")
            source.add_argument("--history", type=Path, help="show decisions in an offline ITL snapshot only")
            p.add_argument("--at", metavar="HEAD", help="ITL revision within --history")
            p.add_argument("--itl", help="trusted ITL binary for --history")
    for action in ("preview", "update"):
        p = commands.add_parser(action, help="review a submission" if action == "preview" else "review an amendment")
        p.add_argument("target", help="submission file" if action == "preview" else "queue name")
        if action == "preview":
            p.add_argument("--name")
        else:
            p.add_argument("--body", type=Path, help="replacement Markdown instructions")
            p.add_argument("--restart-domain", action="store_true",
                           help="requeue an explicitly interrupted, untouched product domain in a new session")
        p.add_argument("--artifacts", choices=("yes", "no"))
        p.add_argument("--artifact-note", help="public execution guidance for the file router")
        p.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                       help="override one setting, e.g. earlySetup=yes to allow setup before this brief's turn")
        p.add_argument("--reason", default="", help="public reason, without private intake text")
        p.add_argument("--content", action="store_true", help="include instructions in this local review")
        where = p.add_mutually_exclusive_group()
        where.add_argument("--first", action="store_true")
        where.add_argument("--before")
        where.add_argument("--after")
        decision = p.add_mutually_exclusive_group()
        decision.add_argument("--confirm", metavar="PREVIEW", help="apply after interactive approval")
        if action == "preview":
            decision.add_argument("--automatic", metavar="PREVIEW", help="watcher decision for an explicit auto drop")


def listing(root, data, all_entries):
    out = []
    for e in state.everywhere(data):
        archive = e.get("deadLetter", {}).get("archive")
        if not all_entries and (archive or e["state"] in ("done", "removed")):
            continue
        plan = settings.effective(data, e)
        out.append({"name": e["name"], "state": "archived" if archive else e["state"],
                    "phase": e["state"], "kind": plan["kind"], "domain": plan["model"],
                    "family": (e.get("family") or {}).get("key") or e["name"],
                    "added": e.get("added"), "setAside": bool(e.get("deadLetter")),
                    "pendingAdmission": bool(e.get("intake", {}).get("pending")),
                    "earlySetup": plan["earlySetup"], "preparation": early_setup.status(e)})
    return {"inbox": inbox.inventory(root, data), "queue": out, "preparationQueue": early_setup.summary(data),
            "activeFamily": data.get("families", {}).get("active"), "hold": data.get("hold")}


def summary(api, data, entry):
    plan, origins = settings.resolved(data, entry)
    steps = api.steps_of(plan)
    follow = api.steps_of({**plan, "generate": "none"}) if plan["generate"] != "none" else ()
    # Show the per-brief permission beside setup during review. Older run
    # records and the ordinary phase settings keep their existing fields.
    review_keys = {**settings.PHASE_KEYS, "setup": (*settings.PHASE_KEYS["setup"], "earlySetup")}
    phases = {phase: {k: plan[k] for k in keys} if phase + "-start" in (*steps, *follow) else None
              for phase, keys in review_keys.items()}
    if phases.get("domain") is not None:
        phases["domain"]["ending"] = plan["ending"]
    if phases.get("final") is not None:
        phases["final"].update(session="original domain session", cycles="1")
    return {"name": entry["name"], "copy": entry["copy"], "steps": list(steps),
            "settings": plan, "origins": origins,
            "ending": plan["ending"],
            **({"endingLabel": "Ending: open (runs until held)"} if plan["ending"] == "open" else {}),
            "afterGeneration": list(follow),
            "phases": phases,
            "settingsBy": entry.get("settingsBy", "legacy"), "activeFamily": data.get("families", {}).get("active"),
            "queueHeld": bool(data.get("hold")), "family": (entry.get("family") or {}).get("key") or entry["name"],
            "artifacts": entry.get("durableBrief", {}).get("artifacts", {"enabled": False})}


def _decode_utf8(raw: bytes, label: str) -> str:
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Problem(f"{label} must be valid UTF-8") from None


def show(api, root, data, args):
    import brief_lifecycle
    entry = next((e for e in state.everywhere(data) if e["name"] == args.target), None)
    if entry is None:
        raise Problem("brief not found, use intake list --all")
    rows = state.journal_rows(root)
    obj = summary(api, data, entry)
    obj.update({k: entry[k] for k in ("state", "done", "runs", "ranWith", "reviewNote", "finalNote", "added", "ended",
                                      "deadLetter", "problem", "jobCheckpoint", "waiting", "attention", "landed",
                                      "checkpoint", "awaiting", "generatedBy", "queued", "approvedBrief") if k in entry})
    obj["preparation"] = early_setup.status(entry)
    obj["priorPreparations"] = [early_setup.status({"preparation": p})
                                for p in (entry.get("preparation") or {}).get("prior", []) if isinstance(p, dict)]
    obj["preparationQueue"] = early_setup.summary(data)
    obj["lifecycle"] = brief_lifecycle.lifecycle(root, entry, rows)
    obj["intake"] = entry.get("intake")
    obj["decisions"] = [{k: row[k] for k in ("action", "time", "by", "reason", "position", "other", "settings",
                                             "definitionSha256", "reviewAmendment") if k in row} for row in rows
                        if row.get("name") == args.target and row.get("action") in ("add", "set", "move")]
    obj["placement"] = placement(data, entry)
    if args.content:
        source = root / entry["copy"]
        inbox.safe_dir(root, source)
        obj["body"] = db.strip_for_body(_decode_utf8(inbox.read(source), entry["copy"]))
    return obj


def placement(data, entry):
    names = [e["name"] for e in data["entries"] if e["state"] not in ("done", "removed")]
    if entry["name"] not in names:
        return None
    index = names.index(entry["name"])
    return {"position": index + 1, "after": names[index-1] if index else None,
            "before": names[index+1] if index + 1 < len(names) else None}


def authored(api, text):
    """Consume queue directives only. Preserve unrelated front matter."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if db.is_durable_text(text):
        raise Problem("for a portable durable record use brief import-preview and add, preserving its identity")
    over = api.front_matter(text)
    if re.match(r"---[ \t]*\n", text):
        front = re.match(r"---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)", text, re.S)
        if not front:
            raise Problem("incomplete front matter")
        kept, keys = [], []
        for line in front[1].splitlines():
            if not line.lstrip().startswith("queue."):
                kept.append(line)
                continue
            key = line.strip().split(":", 1)[0][6:].strip()
            if key not in over or key in keys:
                raise Problem(f"duplicate or malformed setting {key}")
            keys.append(key)
        text = ("---\n" + "\n".join(kept) + "\n---\n" if any(l.strip() for l in kept) else "") + text[front.end():]
    if not text.strip() or "\0" in text:
        raise Problem("provide nonempty Markdown instructions without null bytes")
    return text, over


def new_document(api, root, data, args, source, name, raw, placement_info, overrides):
    body, own = authored(api, _decode_utf8(raw, source.name))
    declared = own.pop("artifacts", "no")
    attach = args.artifacts or declared
    if attach not in ("yes", "no", "true", "false"):
        raise Problem("queue.artifacts must be yes or no")
    guidance = own.pop("artifactNote", "")
    text = args.artifact_note if args.artifact_note is not None else guidance
    enabled = attach in ("yes", "true")
    if args.artifact_note and not enabled:
        raise Problem("artifact guidance needs --artifacts yes")
    artifacts = brief_artifacts.plan(source, name, enabled, text)
    family = overrides.pop("family", own.pop("family", None))
    own.update(overrides)
    inferred = api.generation_defaults(body, own)
    generates = own.get("generate", "none") != "none"
    planning = generates and own.get("generateKind") == "product-planning"
    guess = "pull-requests" if not planning and (generates or api.pull_requests(body)) else "product"
    settings.checked(own, root=root, source=source.name)
    seed = {"name": name, "kind": guess, "settingsBy": "kind", "settings": own, "auto": inferred}
    flat, origins = settings.resolved(data, seed)
    if flat["proofMode"] == "whole-brief" or api.batch_rollout.ordinary(api, root, source, own):
        raise Problem("whole-brief requires its existing roster review and batch admission")
    for key in own:
        if key not in inferred:
            label = "review override" if key in overrides else "front matter"
            if origins.get(key) == "entry":
                origins[key] = label
            elif origins.get(key) == "opposing family (entry)":
                origins[key] = f"opposing family ({label})"
    if own.get("kind", "auto") == "auto":
        origins["kind"] = "inferred from content"
    review = {name: ("auto" if origins[k].startswith("opposing family") else flat[k])
              for name, k in (("model", "review"), ("client", "reviewClient"), ("effort", "reviewEffort"))}
    return db.build(brief_id=name, body=body, flat_settings=flat, origins=origins, root=root,
                    raw_review=review, family=family, placement=placement_info, artifacts=artifacts,
                    actor=api.who(), reason=args.reason or "Interactive intake")


def attachment_source(root, entry):
    submitted = entry.get("intake", {})
    name = submitted.get("file", entry["name"] + ".md")
    source = root / inbox.INBOX / submitted.get("mode", "manual") / name
    inbox.safe_dir(root, source.parent)
    if Path(name).name != name:
        raise Problem("invalid submission filename")
    return source


def amend(api, root, data, args, entry, position, overrides):
    if entry.get("intake", {}).get("pending"):
        raise Problem("resume the previous intake before changing it")
    if entry["state"] != "queued" or entry["done"] or entry["runs"]:
        raise Problem("an execution has begun. Its approved input stays pinned. Inspect ranWith and use the phase controls")
    if entry.get("wholeBrief") or entry.get("project") or entry.get("member") or entry.get("generatedBy"):
        raise Problem("this entry belongs to a roster, project or generated handoff. Use its existing queue controls")
    if not (overrides or args.body or position or args.artifacts or args.artifact_note is not None):
        raise Problem("supply a setting, a position or replacement instructions")
    if not args.reason.strip():
        raise Problem("explain this change with --reason")
    path = root / entry["copy"]
    inbox.safe_dir(root, path)
    raw = inbox.read(path)
    if approved := entry.get("approvedBrief"):
        import writer_runs
        if db.sha256_bytes(writer_runs._brief_custody_bytes(raw)[0]) != approved["digest"]:
            raise Problem("the checkout and selected writer input disagree. Preserve both for reconciliation")
    if meta := entry.get("durableBrief"):
        doc = db.read_admitted(path, meta["definitionSha256"])
    else:
        body, _ = authored(api, _decode_utf8(raw, path.name))
        effective, origins = settings.resolved(data, entry)
        review = {rk: ("auto" if origins[k].startswith("opposing family") else effective[k])
                  for rk, k in (("model", "review"), ("client", "reviewClient"), ("effort", "reviewEffort"))}
        doc = db.build(brief_id=entry["name"], body=body, flat_settings=effective, origins=origins,
                       raw_review=review, root=root, family=entry.get("family"),
                       lineage={"kind": "legacy-import", "copyPath": entry["copy"]},
                       actor=api.who(), reason="Record the previous settings before the reviewed update")
    body_path = args.body.expanduser() if args.body else None
    replacement = _decode_utf8(inbox.read(body_path), body_path.name) if body_path else None
    if replacement is not None:
        replacement, extra = authored(api, replacement)
        if extra:
            raise Problem("change settings with --set, outside replacement instructions")
    if "family" in overrides:
        raise Problem("reassign family membership with the family controls")
    meta = doc["definition"]["settings"].get("artifacts", {"enabled": False})
    if args.artifacts == "no":
        meta = {"enabled": False}
    if args.artifacts == "yes" and not meta["enabled"]:
        source = attachment_source(root, entry)
        committed_dir = root / brief_artifacts.BASE / entry["name"]
        inbox_dir = source.with_suffix(".artifacts")
        if committed_dir.exists() and not inbox_dir.exists():
            meta = brief_artifacts.reuse_existing(root, entry["name"])
        else:
            meta = brief_artifacts.plan(source, entry["name"], True)
            if committed_dir.exists():
                try:
                    brief_artifacts.check(root, meta)
                except Problem:
                    raise Problem(
                        f"{brief_artifacts.BASE}/{entry['name']} is already committed with different files; "
                        "a different file set needs a successor submission"
                    ) from None
    if args.artifact_note is not None:
        if not meta["enabled"]:
            raise Problem("public guidance requires enabled attachments")
        meta = {**meta, "text": args.artifact_note}
    amended = db.amend(doc, expected=doc["definitionSha256"], actor=api.who(), reason=args.reason,
                       artifacts=meta,
                       body=replacement, settings_updates=overrides, placement_update=position,
                       root=root, check_plan=True)
    flat = db.extract_flat_settings(amended["definition"])
    if (flat["proofMode"] == "whole-brief" or (flat["generate"] != "none") != bool(entry.get("brief"))
            or (bool(entry.get("brief")) and (flat["generateKind"] != "pull-requests") != api.planned(entry))):
        raise Problem("a change of workflow needs a new submission")
    return amended, raw


def review_update(api, root, data, args, entry, changes, *, confirming=False):
    """Keep the launched definition and phase records intact. Only future choices can change."""
    import agent_client
    import run_common
    import writer_runs
    import writer_workspace

    intake = entry.get("intake") or {}
    runs = entry["runs"]
    domain = runs.get("domain")
    if (not domain or "domain-start" not in entry["done"] or "domain-land" in entry["done"]
            or any(phase in runs or phase + "-start" in entry["done"] for phase in ("review", "final"))
            or any(entry.get(k) for k in ("wholeBrief", "member", "project", "staged", "awaiting", "finalNote"))
            or (entry.get("reviewNote") or {}).get("status") not in (None, "pending")
            or domain in (entry.get("landed") or {}) or not intake.get("commit") or intake.get("pending")
            or not entry.get("approvedBrief") or entry.get("settingsBy") != "durable"):
        raise Problem("only a reviewed, unlanded domain with no review started can change its remaining settings")
    if (not changes or set(changes) - {*settings.PHASE_KEYS["review"], "holdAfter"}
            or args.body or args.artifacts or args.artifact_note is not None or not args.reason.strip()):
        raise Problem("supply only future review settings or holdAfter and explain the change with --reason")
    settings.checked(changes, root=root)
    if any(not value for value in changes.values()) or changes.get("review") == "none":
        raise Problem("use explicit settings. Disabling a review requires waive-review")
    approved = entry["approvedBrief"]
    path = root / entry["copy"]
    inbox.safe_dir(root, path)
    doc = db.read_admitted(path, approved["definitionSha256"])
    if (db.queue_metadata(doc, copy_path=entry["copy"]) != entry["durableBrief"]
            or db.sha256_bytes(db.render_definition_only(doc).encode()) != approved["digest"]):
        raise Problem("the original admitted definition has changed")
    authority = writer_workspace.configured(root)
    if not authority:
        raise Problem("a stopped domain needs a writer receipt before its settings can change")
    run = api.single_run.Run(root, domain)
    try:
        successors = [api._review_run_name(entry, phase) for phase in ("review", "final")]
        origin = writer_runs.amendment_origin(authority, run, entry, successors)
        folder = run_common.workspaces(root).get(origin["workspace"])
        if not folder or not folder.is_dir() or folder.resolve() != run.folder.resolve() or run_common.loops_in(folder):
            raise Problem("the stopped domain needs its own idle workspace")
        # A preview reads recorded parents without snapshotting another workspace.
        parents = api._review_parents(folder) if confirming else run_common.working_parents(folder)
        if (len(parents) != 1 or not authority.ancestor(origin["base"], parents[0])
                or authority.ancestor(parents[0], authority.ref(writer_workspace.LINE))):
            raise Problem("the domain needs one unlanded head descended from its original base")
    except (ValueError, run_common.Problem, sqlite3.Error) as exc:
        raise Problem(f"cannot confirm the stopped domain: {exc}") from None
    previous = state.digest(entry)
    before = settings.effective(data, entry)
    state.settings_of(entry).update(changes)
    view = summary(api, data, entry)
    plan = view["settings"]
    amendment = dict(origin, head=parents[0], definitionSha256=doc["definitionSha256"])
    if plan["review"] != "none":
        try:
            agent_client.plan(plan["reviewClient"], plan["review"], plan["reviewEffort"])
        except agent_client.Problem as exc:
            raise Problem(f"review settings: {exc}") from None
        session = plan["reviewSession"]
        api._check_unflagged_session(data, session, "reviewSession")
        if session not in ("new", "previous") and (not run_common.SESSION.fullmatch(session)
                or not api.single_run.has_session(folder, plan["reviewClient"], session)):
            raise Problem("the fixed review session is unavailable in the domain workspace")
        if "review" not in doc["definition"]["prompts"]:
            # A definition admitted without review contains no review template.
            # Bind the missing prompt separately without rewriting any launched bytes.
            pin = intake.get("reviewAmendment", {}).get("templateSha256")
            if pin:
                try:
                    writer_runs.retained_input(authority, pin)
                except (OSError, ValueError) as exc:
                    raise Problem(f"cannot confirm the pinned review template: {exc}") from None
            else:
                first, cont, pin = db._load_template(root, api.single_run.REVIEW_TEMPLATE)
                if not first or not cont:
                    raise Problem("the default review template is unavailable")
            amendment["templateSha256"] = pin
    elif changes.keys() != {"holdAfter"}:
        raise Problem("enable a review before choosing its settings")
    delta = {k: {"from": before[k], "to": v} for k, v in plan.items() if before[k] != v}
    if not delta:
        raise Problem("stale preview. No settings would change" if args.confirm else "no effective settings would change")
    view.update(mode="review-amendment", reviewAmendment=amendment, changes=delta,
                definitionSha256=doc["definitionSha256"], revision=doc["header"]["revision"],
                reason=args.reason, placement=placement(data, entry))
    view["preview"] = state.digest([view, previous, changes])
    if args.content:
        view["body"] = doc["body"]
    return view, entry, doc, path


def restart_domain(api, root, data, args, entry, changes, confirming):
    """Replace an untouched launch, preserving the original run, receipt and brief revision."""
    import run_common
    import writer_runs
    import writer_workspace

    prior = entry.get("intake") or {}
    plan = settings.effective(data, entry)
    if (not data.get("hold") or entry["state"] != "domain" or entry["done"] != ["domain-start"]
            or set(entry["runs"]) != {"domain"} or not prior.get("commit") or prior.get("pending")
            or prior.get("reviewAmendment") or not entry.get("approvedBrief") or plan["kind"] != "product"
            or any(entry.get(k) for k in ("agent", "project", "member", "wholeBrief", "preparation", "reviewNote",
                                          "finalNote", "landed", "staged", "awaiting", "rounds", "generatedBy"))):
        raise Problem("restart needs a held queue and an untouched, reviewed product domain")
    if (args.body or args.artifacts or args.artifact_note is not None or api.position(args)[0]
            or set(changes) - {"prompt", "first", "continue", "session"} or changes.get("session", "new") != "new"):
        raise Problem("a fresh domain restart can change only prompt, first and continue")
    changes["session"] = "new"
    authority = writer_workspace.configured(root)
    if not authority:
        raise Problem("a restart needs the selected writer receipt")
    run = api.single_run.Run(root, entry["runs"]["domain"])
    record = run.read()
    generation = state.digest([run.name, record.get("endedLegReceipt")])[:12]
    successor = f"{entry['name'][:34]}-r{generation}"
    try:
        successors = [api._review_run_name(entry, phase) for phase in ("review", "final")]
        origin = writer_runs.amendment_origin(authority, run, entry, [*successors, successor], restart=True)
        folder = run_common.workspaces(root).get(origin["workspace"])
        if (not folder or folder.resolve() != run.folder.resolve() or run_common.loops_in(folder)
                or (api._review_parents(folder) if confirming else run_common.working_parents(folder)) != [origin["base"]]
                or not authority.ancestor(origin["base"], authority.ref(writer_workspace.LINE))):
            raise Problem("the stopped workspace must be clean and still at its admitted launch base")
        if authority.call("rev-list", "--max-count=1", "--fixed-strings", "--grep=LLM-Trace: " + record["session"],
                          authority.ref(writer_workspace.LINE), "--glob=" + writer_runs.PREFIX + "prepared/*",
                          "--not", origin["base"]):
            raise Problem("the stopped session has commits. Preserve its work and continue the existing run")
    except (ValueError, OSError, run_common.Problem, sqlite3.Error) as exc:
        raise Problem(f"cannot restart the stopped domain: {exc}") from None
    state.transition(entry, "restart-domain", "queue", "confirmed fresh session", generation=generation)
    return dict(origin, run=successor, command=record["launchIntent"])


def ending_warnings(body, ending):
    body = brief_artifacts.strip_section(body)
    if ending == "open":
        warnings = []
        if db.STOP_CLAIM.search(body):
            warnings.append("Remove the Stopping point heading from this open-ended brief")
        if re.search(r"\b(?:finish|done)\s+when\b", body, re.I):
            warnings.append("Replace 'finish when' or 'done when' with progress signals and invariants")
        if not db.DIRECTION.search(body):
            warnings.append("Describe the direction and progress signals under ## Direction and progress")
        return warnings
    if not re.search(r"^##\s+Stopping point\s*$", body, re.I | re.M):
        return ["No explicit stopping point. Add ## Stopping point or declare queue.ending: open"]
    return []


def prepare(api, root, data, args, *, confirming=False):
    """Build on a fresh in-memory queue. Never writes inputs, reserves work or creates a session."""
    updating = args.operation == "update"
    before = None
    approved_pins = None
    where, other = api.position(args)
    position = {"position": where or "end", "other": other}
    changes = settings.settings(args.set)
    if changes.get("prompt") == "verbatim" or (updating and "prompt" not in changes and any(
            e["name"] == args.target and e.get("settings", {}).get("prompt") == "verbatim" for e in data["entries"])):
        changes = settings.settings(args.set, verbatim=True)
    if len(changes) != len(args.set):
        raise Problem("give each override once")
    if other and not any(e["name"] == other and e["state"] not in ("done", "removed") for e in data["entries"]):
        raise Problem("placement needs an unfinished neighbor in the queue")
    note = None
    if updating:
        name = args.target
        restart = None
        if getattr(args, "restart_domain", False):
            entry = next((e for e in data["entries"] if e["name"] == name), None)
            if not entry:
                raise Problem("unknown domain to restart")
            previous = state.digest([entry, placement(data, entry), data.get("hold")])
            restart = restart_domain(api, root, data, args, entry, changes, confirming)
        elif not where:
            current = next((e for e in data["entries"] if e["name"] == name and e["state"] == "domain"), None)
            if current:
                return review_update(api, root, data, args, current, changes, confirming=confirming)
        if not restart:
            entry = api.movable(root, data, name)
            previous = state.digest([entry, placement(data, entry)])
        before = settings.effective(data, entry)
        prior = entry.get("intake") or {}
        # Inclusion may change. The same brief must keep its original files,
        # even when an intervening revision omitted the entire router.
        approved_pins = prior.get("artifactPinsSha256")
        previous_files = (entry.get("durableBrief") or {}).get("artifacts") or {}
        if previous_files.get("enabled"):
            approved_pins = state.digest(previous_files["pins"])
        doc, raw = amend(api, root, data, args, entry, position if where else None, changes)
        source, mode = root / entry["copy"], "manual"
        if where:
            state.remove_entry(data, entry)
            settings.placed(data["entries"], entry, where, other)
        dest = entry["copy"] if entry.get("durableBrief") else f"briefs/accepted/{name}.md"
        meta = db.queue_metadata(doc, copy_path=dest)
        state.update_entry(entry, copy=dest, source=api.shown(root / dest), settingsBy="durable",
                           durableBrief=meta, settings=meta["pinnedSettings"], kind=meta["pinnedSettings"]["kind"])
        if args.body:
            recomputed = [
                f"the brief tells whoever reads it to queue or start it ({where_}): an agent never queues its own brief, so say "
                f"that to the person, outside the brief" for where_ in api.self_commissioning(doc["raw"])
            ]
            if recomputed:
                state.update_entry(entry, warnings=recomputed)
            else:
                state.discard_field(entry, "warnings", None)
    else:
        mode, source = inbox.locate(root, args.target)
        raw, note = inbox.inputs(source)
        name = args.name or settings.name_for(source, set())
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
            raise Problem("use a lowercase queue name with letters, digits and dashes")
        accepted_target = (root / f"briefs/accepted/{name}.md").resolve()
        source_sha = db.sha256_bytes(raw)
        for existing in state.everywhere(data):
            meta = existing.get("intake") or {}
            if meta.get("sourceSha256") == source_sha:
                raise Problem(f"this submission already belongs to {existing['name']}")
            if existing.get("beside"):
                beside_path = Path(existing["beside"]).expanduser()
                if not beside_path.is_absolute():
                    beside_path = root / beside_path
                if beside_path.resolve() == accepted_target:
                    raise Problem("that path is reserved by a pending generator")
            if existing["name"] == name:
                raise Problem(f"{name} already exists. Use intake update for an amendment")
            if meta.get("file") == source.name:
                raise Problem(f"submission file {source.name} already belongs to {existing['name']}. Rename it for a new submission or use intake update {existing['name']}")
        doc = new_document(api, root, data, args, source, name, raw, position, changes)
        dest, previous, prior = f"briefs/accepted/{name}.md", None, {}
        inbox.safe_dir(root, root / dest)
        entry = api.make_entry(root, data, root / dest, name, where, other, reviewed_text=doc["raw"])
        if entry.get("brief") and not api.planned(entry):
            state.update_entry(entry, routingFile=str(Path(entry["brief"]).with_suffix(".routing.json")))
    inbox.safe_dir(root, root / dest)
    if (root / dest) != source and (root / dest).exists():
        raise Problem(f"{dest} already exists")
    from checkpoint import MAX_BLOB
    if len(doc["raw"].encode()) > MAX_BLOB:
        raise Problem("the admitted record exceeds the checkpoint size limit")
    db.validate_definition(doc["definition"], root=root, check_plan=True)
    view = summary(api, data, entry)
    settings.validate_early_setup(view["settings"], entry)
    # Fixed sessions are prerequisites. Check their availability without
    # resolving a late-bound previous session or drifting to today's defaults.
    rules = doc["definition"]["runtimeRules"]["phases"]
    if any(r["enabled"] and r["session"]["rule"] == "fixed" for r in rules.values()):
        status = db.portability_check(doc, root, queue_data=data)
        for missing in status["missingPrerequisites"]:
            if missing["kind"] in ("session", "flagged-session"):
                raise Problem(f"{missing['phase']} session unavailable. {missing['detail']}")
    if view["settings"]["generate"] != "none" and not api.planned(entry):
        urls = api.pull_requests(doc["body"])
        if not urls:
            raise Problem("PR generation requires pull request URLs")
        state.update_entry(entry, pullRequests=urls)
    attachments = view["artifacts"]
    if attachments["enabled"]:
        pins = state.digest(attachments["pins"])
        if approved_pins and pins != approved_pins:
            raise Problem("attachments differ from the approved files. A different file set needs a successor submission")
        if (root / attachments["router"]).parent.exists():
            brief_artifacts.check(root, attachments)
            if updating and not approved_pins:
                # Older disabled records may lack an inventory fingerprint.
                # A checkout alone cannot establish a previous approval.
                if not prior.get("commit"):
                    raise Problem("cannot verify earlier attachments. Use a successor submission")
                brief_artifacts.check(root, attachments, revision=prior["commit"])
        approved_pins = pins
    body = doc["body"]
    fingerprint = db.sha256_bytes(raw)
    warnings = list(entry.get("warnings", []))
    if not entry.get("brief") or view["ending"] == "open":
        warnings.extend(ending_warnings(body, view["ending"]))
    if not updating and source.with_suffix(".artifacts").exists() and not view["artifacts"]["enabled"]:
        warnings.append("Files are present but excluded. Select --artifacts yes to include them")
    view.update(mode=mode, revision=doc["header"]["revision"], definitionSha256=doc["definitionSha256"],
                placement=placement(data, entry), warnings=warnings, reason=args.reason, hasIntakeNote=note is not None,
                headings=re.findall(r"^#{1,3}\s+(.+)$", brief_artifacts.strip_section(body), re.M)[:30],
                changes={k: {"from": before[k], "to": v} for k, v in view["settings"].items()
                         if before and before[k] != v})
    if updating and restart:
        view["domainRestart"] = restart
    if view["settings"]["prompt"] == "verbatim":
        view["domainLaunch"] = {"texts": "inline with {brief} only", "subagents": "client defaults"}
    # Exclude generated changelog timestamps; include the actual reviewed source and private note.
    request = state.digest([args.operation, name, view, previous, fingerprint, source.name,
                            db.sha256_bytes(note) if note is not None else None])
    view["preview"] = request
    # A different brief's transient activity does not change this plan.
    view["preparationQueue"] = early_setup.summary(data)
    view["preparation"] = early_setup.status(entry)
    if args.content:
        view["body"] = body
        if note is not None:
            view["privateNote"] = _decode_utf8(note, source.with_suffix(".intake.md").name)
    received = datetime.fromtimestamp(source.stat().st_ctime, timezone.utc).isoformat()
    intake = {"mode": prior.get("mode", mode), "sourceSha256": prior.get("sourceSha256", fingerprint),
              "file": prior.get("file", source.name), "request": request,
              "pending": True, "documentSha256": db.sha256_bytes(doc["raw"].encode()),
              "replaces": fingerprint if source == root / dest else None}
    if updating and (restart or prior.get("domainRestart")):
        intake["domainRestart"] = restart or prior["domainRestart"]
    if approved_pins:
        intake["artifactPinsSha256"] = approved_pins
    if not updating or prior.get("received"):
        intake["received"] = prior.get("received", received)
    state.update_entry(entry, intake=intake)
    return view, entry, doc, attachment_source(root, entry) if updating else source


def generated(root, entry, body):
    """The reviewer commissioned both the planner and the ensuing work."""
    parent = db.read_admitted(root / entry["copy"], entry["durableBrief"]["definitionSha256"])
    definition = parent["definition"]
    flat = db.extract_flat_settings(definition)
    flat["generate"], flat["earlySetup"] = "none", "no"
    doc = db.build(brief_id=entry["name"] + "-brief", body=body, flat_settings=flat,
                   origins={**definition["settings"]["origins"], "generate": "workflow", "earlySetup": "workflow"},
                   prompts={k: v for k, v in definition["prompts"].items() if k != "generate"},
                   raw_review=definition["settings"]["phases"]["review"].get("raw"),
                   family=definition["identity"]["family"], root=root,
                   artifacts=definition["settings"].get("artifacts"),
                   defaults_snapshot=definition["settings"]["defaultsSnapshot"],
                   lineage={"kind": "generated-child", "parentDefinitionSha256": parent["definitionSha256"]},
                   actor="brief_queue.py", reason="Carry the approved plan through generation",
                   at=entry["added"], changelog_kind="generated-handoff")
    return doc["raw"]


def cli(api, root, args):
    from queue_lock import Busy
    try:
        return _cli(api, root, args)
    except (Busy, OSError) as exc:
        raise Problem(f"intake: {exc}") from None


def _cli(api, root, args):
    from intake_delivery import apply, finish
    op = args.operation
    if op == "show" and args.history is not None:
        if args.itl == "":
            raise Problem("--itl must not be empty")
        import intake_events
        from factory_events import report_gap
        history = intake_events.Events(executable="itl" if args.itl is None else args.itl)
        rows = history.read(offline=args.history, at=args.at, **intake_events.BRIEF_EVENTS)
        revisions = [r for r in intake_events.briefs(rows, on_gap=report_gap) if r["name"] == args.target]
        if not revisions:
            raise Problem("no recorded decision for this brief at the selected revision")
        result = {"name": args.target, "revisions": revisions}
    elif op == "show" and args.at is not None:
        raise Problem("--at requires --history")
    elif op == "show" and args.itl is not None:
        raise Problem("--itl requires --history")
    elif op in ("show", "list"):
        home = state.watcher_root(root)
        data = state.read(home)
        result = listing(home, data, args.all) if op == "list" else show(api, home, data, args)
    elif op == "resume":
        result = finish(api, root, args.target)
    elif args.confirm or getattr(args, "automatic", None):
        result = apply(api, root, args, prepare)
    else:
        result = prepare(api, root, state.read(root), args)[0]
    print(json.dumps(result, indent=2, ensure_ascii=False))
