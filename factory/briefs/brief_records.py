"""What a run leaves in its durable brief: the launch and the end of each attempt, and the reviewer's notes.

    brief_records.py review-notes FILE --run RUN   add the reviewer's Markdown section from stdin to FILE's delivery ledger

The queue records launches and landings through the functions below. Reviewers are given the command in their prompt.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from factory.clients import agent_client
from factory.briefs import durable_brief
from factory.briefs import queue_settings
import run_common
from factory.briefs import run_record
from factory.briefs import session_costs
from factory.briefs import single_run

REPO = Path(__file__).resolve().parents[2]
FINAL_WARNING = "The final pass by the original domain agent could not complete."


def _attempt_kind(entry: dict, phase: str, run_name: str, attempt: int) -> str:
    restart = (entry.get("intake") or {}).get("domainRestart") or {}
    if attempt > 1:
        return "continuation"
    return "restart" if phase == "domain" and restart.get("run") == run_name else "original"


def _session_binding_info(home: Path, folder: Path | None, client: str | None, session_id: str | None) -> dict | None:
    if not session_id:
        return None
    info: dict = {"session": session_id, "client": client}
    for base in [folder, home]:
        if not base or not base.is_dir():
            continue
        if client in ("codex", "agy"):
            try:
                bound = agent_client.binding(session_id, base)
            except agent_client.Problem:  # damaged: not available, and no reason to lose the record
                continue
            if bound:
                info["bindingFile"] = f"llm-dlc/loop-summaries/agent-sessions/{session_id}.json"
                if bound.get("thread"):
                    info["threadOrConversationId"] = bound["thread"]
                if bound.get("parent"):
                    info["parent"] = run_common.portable_value(bound["parent"], home)
                info["availableOnHost"] = True
                return info
        elif client == "claude":
            tpath = run_common.transcript(base, session_id)
            if tpath.is_file():
                info["availableOnHost"] = True
                return info
    info["availableOnHost"] = False
    return info


def _session_rule(phase: str, settings: dict) -> str:
    # The final pass uses the session bound at domain launch, even for session=new.
    if phase == "final":
        return "fixed"
    return settings.get("session" if phase == "domain" else f"{phase}Session", "previous")


def _measured_spend(folder: Path) -> dict | None:
    """A known zero costs nothing. An entirely unmeasured run has no price to display."""
    spent = session_costs.spent(folder) if folder.is_dir() else None
    return spent if spent and spent["unknownTurns"] < spent["turns"] else None


def record_launch_on_file(root: Path, entry: dict, phase: str, run_name: str, ran: dict, out: dict, *,
                          handed: dict | None = None, at: str | None = None) -> bool:
    """Append a runtime binding + run start record directly into an admitted durable brief file."""
    copy_rel = entry.get("copy")
    if not copy_rel:
        return False
    path = root / copy_rel
    if not path.is_file():
        return False
    raw = path.read_text()
    if not durable_brief.is_durable_text(raw):
        return False
    doc = durable_brief.parse(raw, strict=True, root=root)
    wdata = single_run.Run(root, run_name).read()
    attempt = max(1, len(wdata.get("legs") or []))
    leg = (wdata.get("legs") or [{}])[-1]
    stamp = at or leg.get("started") or durable_brief.now_utc()
    consumed = leg.get("definitionSha256") or ran.get("definitionSha256")
    revision = leg.get("briefRevision") or ran.get("briefRevision")
    settings = ran.get("settings") or {}
    client = wdata.get("client") or settings.get("client") or settings.get(f"{phase}Client") or (run_record.SETUP_CLIENT if phase == "setup" else None)
    model = out.get("model") or wdata.get("model") or settings.get("model") or settings.get(phase)
    effort = wdata.get("effort") or settings.get("effort") or settings.get(f"{phase}Effort")
    session_id = out.get("session") or wdata.get("session")
    folder = Path(wdata["folder"]) if wdata.get("folder") else None
    binding_info = _session_binding_info(root, folder, client, session_id)
    closed = False
    if _attempt_kind(entry, phase, run_name, attempt) == "restart":
        # The run this one replaces never lands, and a landing is what closes a row. Until 2026-12-21 a restarted
        # brief listed its stopped run as running for good.
        doc, closed, _ = _end_attempt(root, doc, entry, phase, entry["intake"]["domainRestart"]["domain"], stamp, replaced=True)

    ev_key = hashlib.sha256(durable_brief.canonical_json_bytes([entry["name"], phase, run_name, attempt, consumed])).hexdigest()[:14]
    doc, ch1 = durable_brief.deliver_event(doc, {
        "eventId": f"launch-bind-{ev_key}",
        "causalOrder": [stamp, "0-launch", ev_key],
        "kind": "runtime-binding",
        "at": stamp,
        "recordChangelog": False,
        "payload": {
            "phase": phase,
            "attempt": attempt,
            "state": "running",
            "selectionRule": "new" if phase == "setup" else _session_rule(phase, settings),
            "bindingPoint": "phase-start",
            "definitionSha256": consumed,
            "revision": revision,
            "run": run_name,
            "client": client,
            "model": model,
            "effort": effort,
            "resolvedSession": binding_info,
            **({"handover": run_common.portable_value(handed, root)} if handed else {}),
            "workspace": wdata.get("workspace"),
            "baseRevision": wdata.get("base"),
            "hostAdmission": {
                "requested": ran.get("requestedEnvelope"),
                "admitted": {"memory": wdata.get("memory"), "cycles": wdata.get("cycles")},
                "decision": "admitted",
            },
        },
    })
    doc, ch2 = durable_brief.deliver_event(doc, {
        "eventId": f"launch-run-{ev_key}",
        "causalOrder": [stamp, "0-launch", ev_key],
        "kind": "run-recorded",
        "at": stamp,
        "recordChangelog": False,
        "payload": {
            "runId": run_name,
            "phase": phase,
            "attempt": attempt,
            "attemptKind": _attempt_kind(entry, phase, run_name, attempt),
            "status": "running",
            "definitionSha256": consumed,
            "briefRevision": revision,
            "client": client,
            "model": model,
            "effort": effort,
            "session": session_id,
            "workspace": wdata.get("workspace"),
            "baseRevision": wdata.get("base"),
            "startedAt": stamp,
        },
    })
    if closed or ch1 or ch2:
        durable_brief.write_atomic(path, doc["raw"])
        return True
    return False


def _end_attempt(root: Path, doc: dict, entry: dict, phase: str, run_name: str, stamp: str, *,
                 landed_commit: str | None = None, replaced: bool = False) -> tuple[dict, bool, dict]:
    """Deliver how a run's last attempt ended to its binding and its row: landed, or stopped and REPLACED by a fresh
    start. Returns the document, whether it changed, and what the attempt was."""
    run_obj = single_run.Run(root, run_name)
    wdata = run_obj.read()
    attempt = max(1, len(wdata.get("legs") or []))
    leg = (wdata.get("legs") or [{}])[-1]
    launch = next((r for r in doc["delivery"].get("runs", [])
                   if (r.get("runId"), r.get("phase"), r.get("attempt")) == (run_name, phase, attempt)), {})
    # At a restart the queue already points to the successor. It cannot identify the old input.
    queued = wdata.get("queue") or {}
    if not queued and not replaced:
        queued = (entry.get("ranWith") or {}).get(phase) or {}
    consumed = leg.get("definitionSha256") or launch.get("definitionSha256") or queued.get("definitionSha256")
    revision = leg.get("briefRevision") or launch.get("briefRevision") or queued.get("briefRevision")
    failed = leg.get("status", (wdata.get("loop") or {}).get("status")) not in (None, 0)
    spent = _measured_spend(run_obj.dir)
    # The successor's launch can date the observation, never the predecessor's exit.
    ended = (wdata.get("loop") or {}).get("ended") or leg.get("ended") or (None if replaced else stamp)
    how, stamp = ("stop", ended or stamp) if replaced else ("land", stamp)
    ev_key = hashlib.sha256(durable_brief.canonical_json_bytes(
        [entry["name"], phase, run_name, attempt, "replaced" if replaced else landed_commit or "landed"])).hexdigest()[:14]
    landed = {} if replaced else {"landedRevision": landed_commit}
    doc, ch1 = durable_brief.deliver_event(doc, {
        "eventId": f"{how}-bind-{ev_key}",
        "causalOrder": [stamp, f"1-{how}", ev_key],
        "kind": "runtime-binding",
        "at": stamp,
        "recordChangelog": False,
        "payload": {
            "phase": phase,
            "attempt": attempt,
            "state": "stopped" if replaced else "failed" if failed else "completed",
            "definitionSha256": consumed,
            "revision": revision,
            "run": run_name,
            **landed,
        },
    })
    doc, ch2 = durable_brief.deliver_event(doc, {
        "eventId": f"{how}-run-{ev_key}",
        "causalOrder": [stamp, f"1-{how}", ev_key],
        "kind": "run-recorded",
        "at": stamp,
        "recordChangelog": False,
        "payload": {
            "runId": run_name,
            "phase": phase,
            "attempt": attempt,
            "status": "stopped" if replaced else "failed" if failed else "established",
            "definitionSha256": consumed,
            "briefRevision": revision,
            **landed,
            "endedAt": ended,
            **({"usage": {"usd": round(spent["usd"], 4), "unknownTurns": spent.get("unknownTurns", 0), "source": f"single-{run_name}/turns.jsonl"}} if spent else {}),
        },
    })
    return doc, ch1 or ch2, {"key": ev_key, "failed": failed, "consumed": consumed, "revision": revision}


def record_landing_on_file(root: Path, entry: dict, phase: str, run_name: str, landed_commit: str | None, *,
                           at: str | None = None) -> bool:
    """Update a durable brief file's delivery section after a phase lands (without mutating definitionSha256)."""
    copy_rel = entry.get("copy")
    if not copy_rel:
        return False
    path = root / copy_rel
    if not path.is_file():
        return False
    raw = path.read_text()
    if not durable_brief.is_durable_text(raw):
        return False
    doc = durable_brief.parse(raw, strict=True, root=root)
    stamp = at or durable_brief.now_utc()
    doc, changed, ended = _end_attempt(root, doc, entry, phase, run_name, stamp, landed_commit=landed_commit)
    result = False
    if phase == "domain":
        warning = (entry.get("finalNote") or {}).get("status") == "warning"
        doc, result = durable_brief.deliver_event(doc, {
            "eventId": f"land-res-{ended['key']}",
            "kind": "result-recorded",
            "at": stamp,
            "actor": "brief_queue.py",
            "reason": f"Landed {run_name} at {landed_commit or 'HEAD'}",
            "payload": {
                "status": "failed" if ended["failed"] else "completed-with-caveats" if warning else "completed",
                **({"caveats": [FINAL_WARNING]} if warning else {}),
                "summary": f"Domain run {run_name} landed at {landed_commit or 'current line'}.",
                "consumedDefinitionSha256": ended["consumed"],
                "consumedRevision": ended["revision"],
                "resultRevision": landed_commit,
                "publicationState": "pending-publication",
            },
        })
    if changed or result:
        durable_brief.write_atomic(path, doc["raw"])
        return True
    return False


def record_review_notes_on_file(path: Path, review_run: str, notes: str, *, at: str | None = None) -> bool:
    """Record pre-landing review-fixer notes as a delivery annotation on a durable brief without changing definitionSha256."""
    raw = path.read_text()
    if not durable_brief.is_durable_text(raw):
        return False
    doc = durable_brief.parse(raw, strict=True)
    doc, changed = durable_brief.add_review_notes(doc, review_run, notes, at or durable_brief.now_utc())
    if changed:
        durable_brief.write_atomic(path, doc["raw"])
    return changed


def main(argv: list[str] | None = None, root: Path = REPO) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    notes = parser.add_subparsers(dest="command", required=True).add_parser(
        "review-notes", help="add the reviewer's Markdown section from stdin to the delivery ledger")
    notes.add_argument("file", type=Path)
    notes.add_argument("--run", required=True, help="the reviewer run name")
    args = parser.parse_args(argv)
    try:
        path = root / args.file.expanduser()
        if not run_record.NAME.fullmatch(args.run) or not durable_brief.is_durable_text(path.read_text()):
            raise durable_brief.Problem("review-notes needs a durable brief and a reviewer run name")
        text = sys.stdin.read().strip()
        if run_record.review_notes_of(text) != text:
            raise durable_brief.Problem(f"provide one nonempty {run_record.REVIEW_SECTION} section on stdin")
        applied = record_review_notes_on_file(path, args.run, text)
    except (queue_settings.Problem, OSError, ValueError) as exc:
        print(f"brief_records.py: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"reviewRun": args.run, "applied": applied}, indent=2))
    return 0
