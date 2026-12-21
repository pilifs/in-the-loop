#!/usr/bin/env python3
"""Operator CLI and queue/history bridge for durable brief records (`durable-brief/v1`).

Supports:
  inspect, diff, preview-migrate, export, amend, adopt-defaults, rebind,
  portability, import-preview, review-notes, deliver, sync-entry

Available standalone (`python3 llm-dlc/tools/brief_records.py ...`) or as
`python3 llm-dlc/tools/brief_queue.py brief ...`.

Standard library only.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import agent_client
import brief_batch
import durable_brief
import families
import queue_settings
import queue_state
import rounds
import run_common
import run_record
import session_costs
import single_run

REPO = Path(__file__).resolve().parents[2]
FINAL_WARNING = "The final pass by the original domain agent could not complete."
LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")


def _attempt_kind(entry: dict, phase: str, run_name: str, attempt: int) -> str:
    restart = (entry.get("intake") or {}).get("domainRestart") or {}
    if attempt > 1:
        return "continuation"
    return "restart" if phase == "domain" and restart.get("run") == run_name else "original"


def _watcher_home(root: Path, override: Path | None = None) -> Path:
    if override is not None:
        return override.expanduser().resolve()
    try:
        return queue_state.watcher_root(root)
    except queue_settings.Problem:
        return root


def _read_queue_safe(home: Path) -> dict:
    try:
        return queue_state.read(home)
    except queue_settings.Problem:
        return {"version": 1, "defaults": {}, "entries": []}


def _find_entry(data: dict, target: str) -> dict | None:
    for entry in queue_state.everywhere(data):
        if entry.get("name") == target:
            return entry
    # Also allow matching by copy path or basename
    norm = target.lstrip("./")
    for entry in queue_state.everywhere(data):
        if entry.get("copy") == norm or Path(entry.get("copy") or "").name == Path(norm).name:
            return entry
        if (entry.get("durableBrief") or {}).get("briefId") == target:
            return entry
    return None


def _git_log_for_file(root: Path, rel_path: str) -> list[dict]:
    """Commit history for REL_PATH in ascending chronological order (read-only)."""
    r = subprocess.run(
        ["git", "log", "--reverse", "--format=%H\t%aI\t%an\t%s", "--", rel_path],
        cwd=root,
        capture_output=True,
        text=True,
    )
    if r.returncode != 0:
        return []
    out = []
    for line in r.stdout.splitlines():
        parts = line.split("\t", 3)
        if len(parts) == 4:
            out.append({"commit": parts[0], "at": parts[1], "author": parts[2], "subject": parts[3]})
    return out


def _git_show(root: Path, rev: str, rel_path: str) -> str | None:
    r = subprocess.run(["git", "show", f"{rev}:{rel_path}"], cwd=root, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def _attempt_receipts(home: Path, folder: Path | None, session_id: str | None) -> list[dict]:
    """Read `agent-sessions/attempts/<sid>/*.given.json` from home or run workspace."""
    if not session_id:
        return []
    found = []
    seen = set()
    for base in [folder, home]:
        if not base:
            continue
        adir = base / "llm-dlc" / "loop-summaries" / "agent-sessions" / "attempts" / session_id
        if not adir.is_dir():
            continue
        for p in sorted(adir.glob("*.given.json")):
            if p.name in seen:
                continue
            seen.add(p.name)
            try:
                doc = json.loads(p.read_text())
            except (OSError, ValueError):
                continue
            found.append({
                "file": p.name,
                "path": str(p.relative_to(base)),
                "at": doc.get("started") or doc.get("at"),
                "client": doc.get("client"),
                "model": doc.get("model"),
                "effort": doc.get("effort"),
                "workspace": doc.get("workspace"),
            })
    return found


def _clean_rev(value) -> str | None:
    if not value:
        return None
    parts = str(value).strip().split()
    return parts[0] if parts else None


def _trim_summary(text: str, limit: int = 600) -> str:
    flat = " ".join(text.splitlines()).strip()
    if len(flat) <= limit:
        return flat
    cut = flat[:limit]
    # Prefer sentence boundary, else word boundary
    for sep in (". ", "; "):
        idx = cut.rfind(sep)
        if idx >= limit // 2:
            return cut[: idx + 1].strip()
    sp = cut.rfind(" ")
    return (cut[:sp].rstrip(" ,;:") + "…") if sp > 0 else cut


def _session_binding_info(home: Path, folder: Path | None, client: str | None, session_id: str | None) -> dict | None:
    if not session_id:
        return None
    info: dict = {"session": session_id, "client": client}
    for base in [folder, home]:
        if not base or not base.is_dir():
            continue
        if client in ("codex", "agy"):
            bound = agent_client.binding(session_id, base)
            if bound:
                info["bindingFile"] = f"llm-dlc/loop-summaries/agent-sessions/{session_id}.json"
                if bound.get("thread"):
                    info["threadOrConversationId"] = bound["thread"]
                if bound.get("forkOf"):
                    info["forkOf"] = run_common.portable_value(bound["forkOf"], home)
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


def _parse_loop_record_header(path: Path) -> dict:
    """Extract model/effort/status lines from a `loop-summaries/TIME-single-RUN.md` record when available."""
    out: dict = {}
    try:
        text = path.read_text(errors="replace")[:4000]
    except OSError:
        return out
    if m := re.search(r"(?:model|Model)\s*[:=]\s*`?([A-Za-z0-9._-]+)`?", text):
        out["model"] = m.group(1)
    if m := re.search(r"(?:effort|Effort)\s*[:=]\s*`?([A-Za-z0-9._-]+)`?", text):
        out["effort"] = m.group(1)
    return out


def _session_rule(phase: str, settings: dict) -> str:
    # The final pass uses the session bound at domain launch, even for session=new.
    if phase == "final":
        return "fixed"
    return settings.get("session" if phase == "domain" else f"{phase}Session", "previous")


def _measured_spend(folder: Path) -> dict | None:
    """A known zero costs nothing. An entirely unmeasured run has no price to display."""
    spent = session_costs.spent(folder) if folder.is_dir() else None
    return spent if spent and spent["unknownTurns"] < spent["turns"] else None


def _collect_run_records(home: Path, root: Path, entry: dict) -> tuple[list[dict], list[dict]]:
    """Collect per-phase, per-attempt runs and runtime bindings from watch.json, turns.jsonl, and attempts."""
    runs_out: list[dict] = []
    bindings_out: list[dict] = []
    runs_map = entry.get("runs") or {}
    ran_with = entry.get("ranWith") or {}
    landed_map = entry.get("landed") or {}
    wb = entry.get("wholeBrief") or {}

    for phase in queue_state.PHASES:
        run_name = runs_map.get(phase)
        if not run_name:
            continue
        run_obj = single_run.Run(home, run_name)
        wdata = run_obj.read()
        if not wdata and home != root:
            run_obj = single_run.Run(root, run_name)
            wdata = run_obj.read()
        folder = Path(wdata["folder"]) if wdata.get("folder") else None
        rw = wdata.get("queue") or ran_with.get(phase) or {}
        rw_settings = rw.get("settings") or {}
        client = wdata.get("client") or rw_settings.get("client") or rw_settings.get(f"{phase}Client")
        if phase == "setup" and not client:
            client = run_record.SETUP_CLIENT
        session_id = wdata.get("session")
        binding_info = _session_binding_info(home, folder, client, session_id)
        attempts_given = _attempt_receipts(home, folder, session_id)
        spent = _measured_spend(run_obj.dir)
        legs = wdata.get("legs") or []
        selection = _session_rule(phase, entry.get("settings") or {})
        if not legs:
            # Missing watch.json or pre-leg run: preserve what we know and label unknown parts
            land_step = "domain-land" if phase in ("review", "final") else f"{phase}-land"
            is_landed = land_step in (entry.get("done") or [])
            state = "completed" if is_landed else "unknown-historical"
            bindings_out.append({
                "phase": phase,
                "attempt": 1,
                "state": state,
                "definitionSha256": rw.get("definitionSha256"),
                "revision": rw.get("briefRevision"),
                "selectionRule": selection,
                "bindingPoint": "phase-start",
                "run": run_name,
                "client": client,
                "model": rw_settings.get("model") or rw_settings.get(phase),
                "effort": rw_settings.get("effort") or rw_settings.get(f"{phase}Effort"),
                "resolvedSession": binding_info,
                "landedRevision": _clean_rev(landed_map.get(run_name)),
                "launchReceipt": None,
                "note": "watch.json absent on this host; reconstructed from queue entry",
            })
            runs_out.append({
                "runId": run_name,
                "phase": phase,
                "attempt": 1,
                "attemptKind": _attempt_kind(entry, phase, run_name, 1),
                "status": "established" if is_landed else "unknown",
                "definitionSha256": rw.get("definitionSha256"),
                "briefRevision": rw.get("briefRevision"),
                "client": client,
                "model": rw_settings.get("model") or rw_settings.get(phase),
                "effort": rw_settings.get("effort") or rw_settings.get(f"{phase}Effort"),
                "session": session_id,
                "landedRevision": _clean_rev(landed_map.get(run_name)),
                "usage": {"usd": spent["usd"], "unknownTurns": spent.get("unknownTurns", 0), "source": "turns.jsonl"} if spent else None,
                "receipts": [],
            })
            continue

        # Correlate each leg individually so leg-level model overrides (e.g. Brief 17 leg 1 vs leg 2) stay distinct!
        for idx, leg in enumerate(legs, 1):
            leg_started = leg.get("started")
            leg_ended = leg.get("ended")
            leg_status = leg.get("status")
            rec_path = leg.get("record")
            rec_info = _parse_loop_record_header(Path(rec_path)) if rec_path and Path(rec_path).is_file() else {}
            # Match closest attempt receipt by timestamp prefix if available
            matched_attempt = None
            if leg_started and attempts_given:
                stamp_compact = leg_started.replace("-", "").replace(":", "")[:13]  # YYYYMMDDTHHMM
                matched_attempt = next((a for a in attempts_given if stamp_compact in a["file"]), None)
            leg_client = leg.get("client") or (matched_attempt or {}).get("client") or client
            leg_model = (
                leg.get("model")
                or (matched_attempt or {}).get("model")
                or rec_info.get("model")
                or (wdata.get("model") if idx == len(legs) else rw_settings.get("model") or wdata.get("model"))
            )
            leg_effort = (
                leg.get("effort")
                or (matched_attempt or {}).get("effort")
                or rec_info.get("effort")
                or wdata.get("effort")
            )
            running_now = idx == len(legs) and leg_ended is None and run_obj.running()
            if running_now:
                b_state = "running"
                r_status = "running"
            elif leg_status == 0:
                b_state = "completed"
                r_status = "established" if (landed_map.get(run_name) or wdata.get("landed")) else "completed"
            elif leg_status is not None:
                b_state = "failed"
                r_status = "failed"
            else:
                b_state = "stopped" if wdata.get("stopAsked") else "running" if leg_ended is None else "unknown-historical"
                r_status = "stopped" if wdata.get("stopAsked") else "open"

            receipts = []
            if rec_path:
                receipts.append(run_common.portable(rec_path, home))
            if matched_attempt:
                receipts.append(matched_attempt["path"])
            if binding_info and binding_info.get("bindingFile"):
                receipts.append(binding_info["bindingFile"])

            handover_info = entry.get("handover") if phase == "domain" else (entry.get("reviewHandover") if phase == "review" else None)
            bindings_out.append({
                "phase": phase,
                "attempt": idx,
                "state": b_state,
                "selectionRule": selection,
                "bindingPoint": "attempt-launch" if idx > 1 else "phase-start",
                "run": run_name,
                "client": leg_client,
                "model": leg_model,
                "effort": leg_effort,
                "providerModel": leg.get("runs") or wdata.get("runs"),
                "resolvedSession": binding_info,
                **({"handover": run_common.portable_value(handover_info, home)} if handover_info else {}),
                "workspace": wdata.get("workspace"),
                "baseRevision": _clean_rev(leg.get("base") or wdata.get("base")),
                "landedRevision": _clean_rev(landed_map.get(run_name) or wdata.get("landed")),
                "definitionSha256": leg.get("definitionSha256", rw.get("definitionSha256")),
                "revision": leg.get("briefRevision", rw.get("briefRevision")),
                "launchReceipt": matched_attempt or ({"path": run_common.portable(rec_path, home)} if rec_path else None),
                "hostAdmission": {
                    "requested": rw.get("requestedEnvelope"),
                    "admitted": {"memory": wdata.get("memory"), "cycles": wdata.get("cycles")},
                    "decision": "admitted",
                },
            })
            runs_out.append({
                "runId": run_name,
                "phase": phase,
                "attempt": idx,
                "attemptKind": _attempt_kind(entry, phase, run_name, idx),
                "status": r_status,
                "client": leg_client,
                "model": leg_model,
                "effort": leg_effort,
                "session": session_id,
                "workspace": wdata.get("workspace"),
                "baseRevision": _clean_rev(leg.get("base") or wdata.get("base")),
                "landedRevision": _clean_rev(landed_map.get(run_name) or wdata.get("landed")),
                "startedAt": leg_started,
                "endedAt": leg_ended,
                "exitStatus": leg_status,
                "definitionSha256": leg.get("definitionSha256", rw.get("definitionSha256")),
                "briefRevision": leg.get("briefRevision", rw.get("briefRevision")),
                "usage": (
                    {"usd": round(spent["usd"], 4), "unknownTurns": spent.get("unknownTurns", 0), "source": f"single-{run_name}/turns.jsonl"}
                    if (spent and idx == len(legs))
                    else None
                ),
                "receipts": receipts,
            })

    # Include Brief 17 external-generation receipts if present
    if wb.get("path"):
        folder = root / wb["path"]
        if folder.is_dir():
            with contextlib.suppress(Exception):
                gen = brief_batch.generation(folder)
                if gen and gen.get("origin") == "external":
                    bindings_out.append({
                        "phase": "generate",
                        "attempt": gen.get("sequence", 1),
                        "state": "external",
                        "selectionRule": "external-import",
                        "bindingPoint": "external-import",
                        "author": gen.get("author"),
                        "importer": gen.get("importer"),
                        "launchReceipt": {
                            "path": f"{wb['path']}/generate/{gen['sequence']:08}.json",
                            "seal": gen.get("seal"),
                            "submissionSha256": gen.get("submissionSha256"),
                        },
                    })
                    runs_out.append({
                        "runId": f"external-gen-{gen.get('sequence', 1)}",
                        "phase": "generate",
                        "attempt": gen.get("sequence", 1),
                        "attemptKind": "external",
                        "status": "established",
                        "author": gen.get("author"),
                        "importer": gen.get("importer"),
                        "startedAt": gen.get("at"),
                        "endedAt": gen.get("at"),
                        "usage": {
                            "externalCostUsd": gen.get("externalCostUsd"),
                            "landingCostUsd": gen.get("landingCostUsd"),
                            "source": f"{wb['path']}/generate/{gen['sequence']:08}.json",
                        },
                        "receipts": [f"{wb['path']}/generate/{gen['sequence']:08}.json"],
                    })

    return runs_out, bindings_out


def _journal_events_for(root: Path, home: Path, entry_name: str, family_key: str | None, parent_name: str | None = None) -> list[dict]:
    """Read queue.jsonl and queue-journal/ (merging home's uncommitted journal rows if distinct) for this brief."""
    rows: list[dict] = []
    seen = set()

    def _add_from(base: Path):
        for r in queue_state.journal_rows(base):
            key = (r.get("time"), r.get("action"), r.get("name"), r.get("id"), json.dumps(r.get("settings"), sort_keys=True) if r.get("settings") else None)
            if key in seen:
                continue
            r_name = r.get("name")
            r_fam = r.get("family")
            if isinstance(r_fam, dict):
                r_fam = r_fam.get("key")
            matches = (
                r_name == entry_name
                or (parent_name and r_name == parent_name)
                or (family_key and r_fam == family_key)
                or (family_key and r_name == family_key)
                or (r.get("generatedBy") == entry_name)
                or (parent_name and r.get("generatedBy") == parent_name)
            )
            if matches:
                seen.add(key)
                rows.append(r)

    _add_from(root)
    if home.resolve() != root.resolve():
        _add_from(home)
    rows.sort(key=lambda r: str(r.get("time") or ""))
    return rows


def _collect_rounds_info(root: Path, home: Path, entry_name: str, entry: dict | None, journal: list[dict]) -> dict:
    """Gather family member defaults, declared/sealed/withdrawn rounds, views, and forecast info."""
    members: dict = {}
    qdata = _read_queue_safe(home)
    fam_key = families.key_of(entry) if entry else entry_name
    fam_cfg = ((qdata.get("families") or {}).get("settings") or {}).get(fam_key) or {}
    if fam_cfg.get("members"):
        members["defaults"] = fam_cfg["members"]
    if entry and isinstance((entry.get("member") or {}).get("settings"), dict):
        members["frozenMemberSettings"] = entry["member"]["settings"]
        members["frozenMemberOrigins"] = entry["member"].get("settingsFrom") or {}

    rounds_dir = root / "llm-dlc" / "loops" / "rounds" / entry_name
    declared_rounds = []
    views_out = []
    withdrawn_by_round = {}
    for ev in journal:
        if ev.get("action") == "delegate-withdrawn" and ev.get("round") is not None:
            withdrawn_by_round[str(ev["round"])] = {
                "at": ev.get("time"),
                "by": ev.get("by"),
                "reason": ev.get("reason"),
            }
    if rounds_dir.is_dir():
        for sub in sorted(rounds_dir.iterdir()):
            if not sub.is_dir():
                continue
            decl_path = sub / "declaration.json"
            if not decl_path.is_file():
                continue
            try:
                decl = json.loads(decl_path.read_text())
            except (OSError, ValueError):
                continue
            r_id = str(decl.get("round") or sub.name)
            seal_files = sorted((sub / "results").glob("*.json")) if (sub / "results").is_dir() else []
            seal_info = None
            if seal_files:
                with contextlib.suppress(OSError, ValueError):
                    sdoc = json.loads(seal_files[-1].read_text())
                    seal_info = {
                        "path": str(seal_files[-1].relative_to(root)),
                        "sealSha256": sdoc.get("sealSha256") or seal_files[-1].stem,
                        "sealedAt": sdoc.get("sealedAt") or sdoc.get("at"),
                        "byOutcome": sdoc.get("byOutcome"),
                    }
            r_entry = {
                "round": r_id,
                "phase": decl.get("phase"),
                "planSha256": decl.get("planSha256"),
                "declarationPath": str(decl_path.relative_to(root)),
                "requires": decl.get("requires") or [],
                "policy": decl.get("policy") or {},
                "settings": decl.get("settings") or {},
                "positions": decl.get("positions") or [],
                **({"sealed": seal_info} if seal_info else {}),
                **({"withdrawn": withdrawn_by_round[r_id]} if r_id in withdrawn_by_round else {}),
            }
            declared_rounds.append(r_entry)
            for vname, vdoc in (decl.get("views") or {}).items():
                views_out.append({"round": r_id, "name": vname, **vdoc})
        forecast_path = rounds_dir / "forecast.json"
        if forecast_path.is_file():
            with contextlib.suppress(OSError, ValueError):
                members["forecast"] = json.loads(forecast_path.read_text())
    if declared_rounds:
        members["rounds"] = declared_rounds
    if views_out:
        members["views"] = views_out
    return members


def _collect_results_evidence(root: Path, copy_path: str | None, entry: dict | None, runs: list[dict]) -> dict:
    """Summarize results, caveats, outer-job receipts (if present), and evidence links from committed files."""
    items: list[dict] = []
    links: list[dict] = []
    caveats: list[str] = []
    summary = "Not yet executed."
    status = "open"
    result_rev = None
    pub_state = "pending-publication"

    final_status = ((entry or {}).get("finalNote") or {}).get("status")
    if final_status == "warning":
        caveats.append(FINAL_WARNING)
    if entry:
        est = entry.get("state")
        if est == "done":
            status = "completed"
            pub_state = "published"
        elif final_status == "pending":
            status = "blocked"
        elif est in queue_state.PHASES:
            status = "running"
        elif est == "removed":
            status = "withdrawn"
        elif entry.get("deadLetter"):
            status = "blocked"
        landed = entry.get("landed") or {}
        if landed:
            result_rev = _clean_rev(list(landed.values())[-1])

    results_page = None
    if copy_path:
        cand = root / Path(copy_path).with_name(Path(copy_path).stem + "-results.md")
        if cand.is_file():
            results_page = cand
            links.append({
                "label": cand.name,
                "path": str(cand.relative_to(root)),
                "sha256": durable_brief.sha256_bytes(cand.read_bytes()),
                "approved": True,
            })
            rtext = cand.read_text(errors="replace")
            # Extract first non-heading paragraph as concise summary
            for para in re.split(r"\n\s*\n", rtext):
                p = para.strip()
                if p and not p.startswith("#") and not p.startswith("|") and not p.startswith("---"):
                    summary = _trim_summary(p, limit=600)
                    break
            # Discover repo-relative links in results page (e.g. verification/storage/two-drives/jobs.json)
            for label, target in LINK_RE.findall(rtext):
                if re.match(r"^[a-z][a-z0-9+.-]*:", target):
                    continue
                tpath_str = target.partition("#")[0]
                if not tpath_str:
                    continue
                resolved = (cand.parent / tpath_str).resolve()
                if resolved.is_file() and resolved.is_relative_to(root.resolve()):
                    rel = str(resolved.relative_to(root.resolve()))
                    if rel.startswith("llm-dlc/loops/records/"):
                        continue
                    if not any(l["path"] == rel for l in links):
                        links.append({
                            "label": label,
                            "path": rel,
                            "sha256": durable_brief.sha256_bytes(resolved.read_bytes()),
                            "approved": True,
                        })
            # Extract caveats from open handover/stopping point mentions if present
            if m := re.search(r"(?ms)^## (?:Stopping point|Open[^\n]*|Handover[^\n]*)\s*\n(.*?)(?=^## |\Z)", rtext):
                for line in m.group(1).splitlines():
                    s = line.strip()
                    if s.startswith("- ") and any(w in s.lower() for w in ("open", "handover", "pending", "remain", "gap", "service", "timer", "off")):
                        caveats.append(s[2:].strip()[:240])

    # Auto-detect two-drive outer jobs ledger when linked or referenced in results page
    two_drives_jobs = root / "verification/storage/two-drives/jobs.json"
    if results_page and "two-drives" in results_page.name and two_drives_jobs.is_file():
        with contextlib.suppress(OSError, ValueError):
            jdoc = json.loads(two_drives_jobs.read_text())
            jobs_list = jdoc if isinstance(jdoc, list) else (jdoc.get("jobs") or [])
            passed, failed = 0, 0
            for j in jobs_list:
                if not isinstance(j, dict):
                    continue
                jst = j.get("status") or j.get("result") or "unknown"
                if jst in ("passed", "pass", "ok"):
                    passed += 1
                elif jst in ("failed", "fail", "error"):
                    failed += 1
                cmd_note = " ".join(j["command"]) if isinstance(j.get("command"), list) else (j.get("title") or j.get("reason") or j.get("note"))
                out_paths = [o.get("path") for o in (j.get("outputs") or []) if isinstance(o, dict) and o.get("path")]
                items.append({
                    "id": j.get("job") or j.get("id") or "job",
                    "kind": "outer-job",
                    "status": jst,
                    "revision": j.get("source") or j.get("revision") or j.get("commit"),
                    "receiptPath": j.get("result") or j.get("resultPath") or (out_paths[0] if out_paths else None),
                    **({"digest": j["resultSha256"]} if j.get("resultSha256") else {}),
                    "note": (f"{cmd_note} -> {', '.join(out_paths)}" if out_paths and cmd_note else cmd_note),
                })
            if passed or failed:
                caveats.insert(0, f"Outer jobs: {passed} passing, {failed} earlier failed attempts (see verification/storage/two-drives/jobs.json)")
            service_file = root / "verification/storage/two-drives/service.json"
            if service_file.is_file():
                with contextlib.suppress(OSError, ValueError):
                    sdoc = json.loads(service_file.read_text())
                    if sdoc.get("handover") or sdoc.get("open") or not sdoc.get("systemTimersActive"):
                        caveats.append(
                            "Open service-account/timer handover at brief completion: install dedicated service account "
                            "and system timers via `bash jobs/systemd/handover-proof-storage.sh 4b524250ce92` "
                            "(see verification/storage/two-drives/service.json)"
                        )
            if not any(l["path"] == "verification/storage/two-drives/jobs.json" for l in links):
                links.append({
                    "label": "two-drives jobs ledger",
                    "path": "verification/storage/two-drives/jobs.json",
                    "sha256": durable_brief.sha256_bytes(two_drives_jobs.read_bytes()),
                    "approved": True,
                })
            if status == "open" and passed:
                status = "completed"
                pub_state = "published"
                if jdoc.get("collectedAt"):
                    result_rev = result_rev or jdoc["collectedAt"]
            for extra_rel in (
                "verification/storage/two-drives/spring.json",
                "verification/storage/two-drives/service.json",
                "verification/storage/two-drives/migration.json",
            ):
                ep = root / extra_rel
                if ep.is_file() and not any(l["path"] == extra_rel for l in links):
                    links.append({
                        "label": Path(extra_rel).name,
                        "path": extra_rel,
                        "sha256": durable_brief.sha256_bytes(ep.read_bytes()),
                        "approved": True,
                    })

    if runs and status == "open":
        status = "running" if any(r.get("status") == "running" for r in runs) else "completed"
    if not results_page and runs:
        last = runs[-1]
        prof = f"{last.get('client') or '?'} / {last.get('model') or '?'} {last.get('effort') or '?'}"
        base_tok = f" at `{last['baseRevision'][:12]}`" if last.get("baseRevision") else ""
        if status == "blocked" and final_status == "pending":
            summary = "The original domain agent’s final pass is pending."
        elif status == "completed" and final_status == "warning":
            summary = "The brief landed with a warning on the final pass."
        elif status == "running":
            summary = f"In progress: `{last.get('phase')}` attempt {last.get('attempt', 1)} running ({prof}{base_tok}); results page pending."
        elif status == "completed":
            summary = f"Completed `{last.get('phase')}` attempt {last.get('attempt', 1)} ({prof}); results page not separately committed."
        else:
            summary = f"Latest attempt `{last.get('phase')}` #{last.get('attempt', 1)} ended `{last.get('status')}` ({prof})."

    return {
        "status": status if not caveats or status != "completed" else "completed-with-caveats",
        "summary": summary,
        "scope": (entry or {}).get("project") or (entry or {}).get("copy") or copy_path,
        "caveats": caveats,
        "consumedDefinitionSha256": None,
        "consumedRevision": None,
        "resultRevision": result_rev,
        "publicationState": pub_state,
        "items": items,
        "evidenceLinks": links,
        "bootstrapRecovered": False,
    }


def reconstruct(
    root: Path,
    target: str,
    *,
    queue_root: Path | None = None,
    include_git_history: bool = True,
    bootstrap_note: str | None = None,
    at_git_rev: str | None = None,
) -> dict:
    """Build a complete `durable-brief/v1` record from a file and/or queue + journal + run + git evidence.

    Strictly read-only: rewrites zero historical receipts or queue files.
    """
    home = _watcher_home(root, queue_root)
    qdata = _read_queue_safe(home)

    target_path = Path(target).expanduser()
    if not target_path.is_absolute() and (root / target_path).is_file():
        target_path = (root / target_path).resolve()
    entry = _find_entry(qdata, target)

    if at_git_rev and not target_path.is_file():
        # Resolve relative path inside repo for historical snapshot reconstruction (e.g. Kafka 38bd739b89)
        rel_str = target.lstrip("./")
    elif target_path.is_file():
        try:
            rel_str = str(target_path.resolve().relative_to(root.resolve()))
        except ValueError:
            rel_str = None
    elif entry and entry.get("copy"):
        rel_str = entry["copy"]
        target_path = root / rel_str
    else:
        raise durable_brief.Problem(f"cannot locate brief file or queue entry {target!r}")

    if at_git_rev:
        if not rel_str:
            raise durable_brief.Problem("--git-rev requires a repository-relative brief path")
        raw_text = _git_show(root, at_git_rev, rel_str)
        if raw_text is None:
            raise durable_brief.Problem(f"no file {rel_str} at git revision {at_git_rev}")
    else:
        raw_text = target_path.read_text()

    parsed = durable_brief.parse(raw_text, strict=durable_brief.is_durable_text(raw_text), root=root)
    if parsed["kind"] == "durable":
        # A historical durable file already contains the definition and delivery for that revision.
        return parsed

    body = parsed["body"]
    fm = parsed["header"] if parsed["kind"] == "legacy" else {}
    brief_id = (entry or {}).get("name") or queue_settings.name_for(Path(rel_str or target_path.name), set())
    fam_obj = (entry or {}).get("family") or ({"key": fm["family"]} if fm.get("family") else {"key": brief_id})
    fam_key = fam_obj["key"] if isinstance(fam_obj, dict) else str(fam_obj)

    # Resolve effective settings + origins faithfully (preserving entry settings over frontmatter, or frontmatter alone if not queued)
    if entry and not at_git_rev:
        flat, origins = queue_settings.resolved(qdata, entry)
        # Preserve raw review settings when opposing-family resolved
        own_rev = entry.get("settings") or {}
        kind_rev = (queue_settings.kind_settings(qdata, entry, flat["kind"]) or {})
        raw_review = {
            "client": own_rev.get("reviewClient") or (kind_rev.get("reviewClient") or (queue_settings.DEFAULTS["reviewClient"],))[0],
            "model": own_rev.get("review") or (kind_rev.get("review") or (queue_settings.DEFAULTS["review"],))[0],
            "effort": own_rev.get("reviewEffort") or (kind_rev.get("reviewEffort") or (queue_settings.DEFAULTS["reviewEffort"],))[0],
        }
    else:
        from brief_queue import generation_defaults, pull_requests
        sim_own = {k: v for k, v in fm.items() if k != "family"}
        auto = generation_defaults(body, sim_own)
        queue_settings.checked(sim_own, source=str(target_path))
        sim_kind = sim_own.get("kind")
        if sim_kind in (None, "auto"):
            planning = sim_own.get("generate", "none") != "none" and sim_own.get("generateKind", "pull-requests") != "pull-requests"
            sim_kind = "pull-requests" if not planning and pull_requests(body) else "product"
        sim_entry = {
            "name": brief_id,
            "kind": sim_kind,
            "settings": sim_own,
            "auto": auto,
            **({queue_settings.SETTINGS_BY: "kind"} if qdata.get("kinds") else {}),
        }
        flat, origins = queue_settings.resolved(qdata, sim_entry)
        raw_review = {
            "client": sim_own.get("reviewClient", flat["reviewClient"]),
            "model": sim_own.get("review", flat["review"]),
            "effort": sim_own.get("reviewEffort", flat["reviewEffort"]),
        }

    # Lineage
    parent_name = (entry or {}).get("generatedBy")
    lineage_kind = "legacy-import"
    if parent_name:
        lineage_kind = "generated-child"
    elif "handoff" in (rel_str or "").lower() and entry is None and flat["generate"] == "none":
        lineage_kind = "handoff-only"
    lineage: dict = {
        "kind": lineage_kind,
        "sourcePath": (entry or {}).get("source") or (run_common.portable(str(target_path), root) if target_path.exists() else rel_str),
        "copyPath": (entry or {}).get("copy") or rel_str,
    }
    if at_git_rev:
        lineage["sourceCommit"] = at_git_rev
    if parent_name:
        lineage["parentBriefId"] = parent_name
        lineage["parentQueueName"] = parent_name
        parent_entry = _find_entry(qdata, parent_name)
        if parent_entry:
            lineage["generationRun"] = (parent_entry.get("runs") or {}).get("generate")
            lineage["generationKind"] = (parent_entry.get("settings") or {}).get("generateKind", "pull-requests")
    if (entry or {}).get("pullRequests"):
        lineage["pullRequests"] = entry["pullRequests"]
    if (entry or {}).get("project"):
        lineage["project"] = entry["project"]
    if (entry or {}).get("reassessmentOf"):
        lineage["reassessmentOf"] = entry["reassessmentOf"]

    # Journal, rounds, dependencies, wholeBrief
    journal = _journal_events_for(root, home, brief_id, fam_key, parent_name=parent_name) if not at_git_rev else []
    members = _collect_rounds_info(root, home, brief_id, entry, journal) if not at_git_rev else {}
    # For historical git snapshots (e.g. Kafka 38bd739b89 / 5af6253766), read forecast.json at that git rev!
    if at_git_rev and rel_str:
        fc_path = f"llm-dlc/loops/rounds/{brief_id}/forecast.json"
        fc_raw = _git_show(root, at_git_rev, fc_path)
        if fc_raw:
            with contextlib.suppress(ValueError):
                members["forecast"] = json.loads(fc_raw)

    dependencies: dict = {}
    parks = (qdata.get("families") or {}).get("parks") or {}
    if fam_key in parks and not at_git_rev:
        dependencies["familyParks"] = [{"family": fam_key, **parks[fam_key]}]
    else:
        # Recover historical family-parked records from journal (e.g. old 08 parked on 07!)
        hist_parks = [
            {"family": ev.get("family") or fam_key, "until": ev.get("until"), "reason": ev.get("reason"), "at": ev.get("time"), "historical": True}
            for ev in journal if ev.get("action") == "family-parked"
        ]
        if hist_parks:
            dependencies["familyParks"] = hist_parks

    wb_def: dict = {}
    if entry and entry.get("wholeBrief"):
        wb_ref = entry["wholeBrief"]
        wb_folder = root / wb_ref["path"]
        if (wb_folder / "roster.json").is_file():
            with contextlib.suppress(OSError, ValueError):
                roster = json.loads((wb_folder / "roster.json").read_text())
                wb_def = {
                    "executionPolicy": roster.get("executionPolicy", "whole-brief"),
                    "rosterPath": wb_ref["path"],
                    "revision": wb_ref["revision"],
                    "briefSha256": roster.get("briefSha256"),
                    "rosterSha256": roster.get("rosterSha256"),
                    "sourceRevision": roster.get("sourceRevision"),
                    "allReady": roster.get("allReady"),
                    "view": roster.get("view"),
                    "after": roster.get("after") or {},
                    "positions": roster.get("positions") or [],
                    **({"supersedes": roster["supersedes"]} if roster.get("supersedes") else {}),
                    "preparationPolicy": ((qdata.get("batchPreparation") or {}).get("entries") or {}).get(brief_id),
                }
                if wb_def.get("after"):
                    dependencies["phaseAfter"] = wb_def["after"]

    git_commits = _git_log_for_file(root, rel_str) if (include_git_history and rel_str and not at_git_rev) else []
    rev_num = max(1, len(git_commits)) if git_commits else 1

    record_kind = "handoff-only" if lineage_kind == "handoff-only" else "runnable"
    doc = durable_brief.build(
        brief_id=brief_id,
        body=body,
        flat_settings=flat,
        origins=origins,
        root=root,
        record_kind=record_kind,
        revision=rev_num,
        predecessor=None,
        queue_name=brief_id,
        family=fam_obj,
        intent=flat["kind"],
        lineage=lineage,
        members=members or None,
        whole_brief=wb_def or None,
        dependencies=dependencies or None,
        raw_review=raw_review,
        actor="brief_records.py reconstruct",
        reason=f"Reconstructed durable record from {'git ' + at_git_rev if at_git_rev else 'repository and queue history'}",
        changelog_kind="legacy-import",
        event_ref=at_git_rev or (rel_str or brief_id),
        at=durable_brief.now_utc(),
    )
    # Give the synthetic legacy-import row a causalOrder after historical commits/journal rows
    if doc["delivery"]["changelog"]:
        doc["delivery"]["changelog"][0]["causalOrder"] = [doc["delivery"]["changelog"][0]["at"], "9-import"]

    # Populate chronological changelog from git commits + queue journal events idempotently
    for idx, c in enumerate(git_commits, 1):
        ev = {
            "eventId": f"git-{c['commit'][:16]}",
            "kind": "changelog",
            "at": c["at"],
            "causalOrder": [c["at"], f"0-git-{idx:04d}", c["commit"][:12]],
            "actor": c["author"],
            "changelogKind": "created" if idx == 1 else "source-amendment",
            "priorRevision": idx - 1 if idx > 1 else None,
            "newRevision": idx,
            "affected": ["body", "frontmatter"],
            "reason": c["subject"],
            "eventRef": c["commit"],
        }
        doc, _ = durable_brief.deliver_event(doc, ev)

    def _rev_at_time(ts: str | None) -> int | None:
        if not git_commits or not ts:
            return None
        chosen = None
        for i_c, c_row in enumerate(git_commits, 1):
            if str(c_row["at"]) <= str(ts):
                chosen = i_c
        return chosen if chosen is not None else 1

    seen_settings: dict[str, str] = {}
    for idx, jev in enumerate(journal, 1):
        act = jev.get("action") or "event"
        if act == "transition" and not jev.get("operations"):
            continue
        ckind = {
            "add": "created",
            "set": "settings-change",
            "brief": "generated-handoff",
            "notes": "setup-handoff",
            "review-notes-mirrored": "review-notes",
            "family-settings": "child-policy-change",
            "family-parked": "round-policy-change",
            "delegate": "round-policy-change",
            "delegate-withdrawn": "round-policy-change",
            "start": "result-recorded",
            "done": "result-recorded",
        }.get(act, "settings-change")
        changes = []
        if isinstance(jev.get("settings"), dict):
            for k, v in sorted(jev["settings"].items()):
                prev_v = seen_settings.get(k)
                changes.append({"field": k, "before": prev_v, "after": v})
                seen_settings[k] = v
        ev_reason = (
            jev.get("reason")
            or (f"{act} ({jev.get('name')})" if jev.get("name") else act)
        )
        ev_time = jev.get("time") or "unknown"
        hist_rev = _rev_at_time(jev.get("time"))
        ev_id = "jq-" + hashlib.sha256(durable_brief.canonical_json_bytes([jev.get("time"), act, jev.get("name"), idx, jev.get("id")])).hexdigest()[:14]
        ev = {
            "eventId": ev_id,
            "kind": "changelog",
            "at": ev_time,
            "causalOrder": [str(jev.get("time") or ""), f"1-jq-{idx:04d}", ev_id],
            "actor": jev.get("by") or "queue",
            "changelogKind": ckind,
            "priorRevision": hist_rev,
            "newRevision": hist_rev,
            "affected": [f"settings.{c['field']}" for c in changes] or [act],
            "changes": changes,
            "reason": ev_reason,
            "eventRef": jev.get("id") or f"queue-journal:{act}:{jev.get('time')}",
        }
        doc, _ = durable_brief.deliver_event(doc, ev)

    # Populate runtime bindings, runs, and results
    if entry and not at_git_rev:
        runs_list, bindings_list = _collect_run_records(home, root, entry)
        for b in bindings_list:
            ev_id = "bind-" + hashlib.sha256(durable_brief.canonical_json_bytes([b.get("phase"), b.get("run"), b.get("attempt")])).hexdigest()[:14]
            doc, _ = durable_brief.deliver_event(doc, {
                "eventId": ev_id,
                "kind": "runtime-binding",
                "at": (b.get("launchReceipt") or {}).get("at") or entry.get("added") or durable_brief.now_utc(),
                "recordChangelog": False,
                "payload": b,
            })
        for r in runs_list:
            ev_id = "run-" + hashlib.sha256(durable_brief.canonical_json_bytes([r.get("runId"), r.get("phase"), r.get("attempt")])).hexdigest()[:14]
            doc, _ = durable_brief.deliver_event(doc, {
                "eventId": ev_id,
                "kind": "run-recorded",
                "at": r.get("startedAt") or entry.get("added") or durable_brief.now_utc(),
                "recordChangelog": False,
                "payload": r,
            })
        res = _collect_results_evidence(root, rel_str, entry, runs_list)
        # A legacy import is made after the fact. Only a launch receipt identifies what ran.
        domain = next((row for row in reversed(runs_list) if row.get("phase") == "domain"), {})
        res["consumedDefinitionSha256"] = domain.get("definitionSha256")
        res["consumedRevision"] = domain.get("briefRevision")
        if bootstrap_note:
            res["bootstrapRecovered"] = True
            res["caveats"] = [*res.get("caveats", []), f"Bootstrap recovery: {bootstrap_note}"]
        doc, _ = durable_brief.deliver_event(doc, {
            "eventId": f"res-{brief_id}-{doc['definitionSha256'][:12]}",
            "kind": "result-recorded",
            "at": entry.get("ended") or durable_brief.now_utc(),
            "actor": "brief_records.py",
            "reason": bootstrap_note or "Recorded observed runs and results from repository evidence",
            "recordChangelog": bool(bootstrap_note),
            "changelogKind": "bootstrap-recovery" if bootstrap_note else "result-recorded",
            "payload": res,
        })
    elif not at_git_rev:
        res = _collect_results_evidence(root, rel_str, None, [])
        doc, _ = durable_brief.deliver_event(doc, {
            "eventId": f"res-file-{brief_id}-{doc['definitionSha256'][:12]}",
            "kind": "result-recorded",
            "at": durable_brief.now_utc(),
            "recordChangelog": False,
            "payload": res,
        })

    return doc


# ---------------------------------------------------------------------------
# Fast single-brief delivery hooks called by brief_queue.py (no full-history scans!)
# ---------------------------------------------------------------------------

def record_launch_on_file(root: Path, entry: dict, phase: str, run_name: str, ran: dict, out: dict, *,
                          handed: dict | None = None, forked: dict | None = None, at: str | None = None) -> bool:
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
    if forked and isinstance(binding_info, dict):
        binding_info["forkOf"] = forked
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


# ---------------------------------------------------------------------------
# CLI parser & execution
# ---------------------------------------------------------------------------

def parser(sub) -> None:
    bp = sub.add_parser("brief", help="inspect, diff, amend, export and preview durable brief records").add_subparsers(
        dest="brief_op", required=True
    )

    ins = bp.add_parser("inspect", help="read-only inspection of a durable or legacy brief (zero side effects)")
    ins.add_argument("target")
    ins.add_argument("--queue-root", type=Path)
    ins.add_argument("--json", action="store_true")

    df = bp.add_parser("diff", help="show definition and delivery diff between two brief files or git revisions")
    df.add_argument("left")
    df.add_argument("right", nargs="?")
    df.add_argument("--from-rev")
    df.add_argument("--to-rev")
    df.add_argument("--queue-root", type=Path)
    df.add_argument("--json", action="store_true")

    pm = bp.add_parser("preview-migrate", help="read-only migration preview reconstructing a durable brief from available evidence")
    pm.add_argument("target")
    pm.add_argument("--queue-root", type=Path)
    pm.add_argument("--no-git-history", action="store_true")
    pm.add_argument("--git-rev", help="reconstruct from a specific git revision snapshot")
    pm.add_argument("--json", action="store_true")

    ex = bp.add_parser("export", help="export a full runnable durable brief or a shareable results copy")
    ex.add_argument("target")
    ex.add_argument("--output", "-o", type=Path, required=True)
    ex.add_argument("--shareable", action="store_true", help="export a shareable-result copy enforcing privacy and embargo boundaries")
    ex.add_argument("--keep-prompts", action="store_true")
    ex.add_argument("--keep-sessions", action="store_true")
    ex.add_argument("--embargo", action="append", default=[], help="extra embargoed evaluator terms to scrub from shareable export")
    ex.add_argument("--queue-root", type=Path)
    ex.add_argument("--no-git-history", action="store_true")
    ex.add_argument("--git-rev")
    ex.add_argument("--bootstrap-note")
    ex.add_argument("--json", action="store_true")

    am = bp.add_parser("amend", help="amend a durable brief with expected predecessor and optional 3-way reconciliation")
    am.add_argument("file", type=Path)
    am.add_argument("--expected", help="expected predecessor definitionSha256 or revision number (default: current)")
    am.add_argument("--set", dest="settings", action="append", default=[], metavar="KEY=VALUE")
    am.add_argument("--body-file", type=Path)
    am.add_argument("--prompt-first", type=Path)
    am.add_argument("--prompt-continue", type=Path)
    am.add_argument("--reason", required=True)
    am.add_argument("--kind", default="settings-change", choices=durable_brief.CHANGELOG_KINDS)
    am.add_argument("--reconcile-base", type=Path, help="common-ancestor durable brief for 3-way conflict reconciliation")
    am.add_argument("--preview", action="store_true")
    am.add_argument("--output", "-o", type=Path)
    am.add_argument("--json", action="store_true")

    ad = bp.add_parser("adopt-defaults", help="preview or explicitly adopt current checkout/queue ambient defaults")
    ad.add_argument("file", type=Path)
    ad.add_argument("--reason")
    ad.add_argument("--preview", action="store_true")
    ad.add_argument("--include-explicit", action="store_true")
    ad.add_argument("--queue-root", type=Path)
    ad.add_argument("--output", "-o", type=Path)
    ad.add_argument("--json", action="store_true")

    rb = bp.add_parser("rebind", help="record an intentional local host rebinding as a durable amendment")
    rb.add_argument("file", type=Path)
    rb.add_argument("--session")
    rb.add_argument("--review-session")
    rb.add_argument("--generate-session")
    rb.add_argument("--workspace")
    rb.add_argument("--client")
    rb.add_argument("--model")
    rb.add_argument("--effort")
    rb.add_argument("--reason", required=True)
    rb.add_argument("--output", "-o", type=Path)
    rb.add_argument("--json", action="store_true")

    for op_name in ("portability", "import-preview"):
        pt = bp.add_parser(op_name, help="clean-checkout preview of pinned plan and host prerequisites (zero side effects)")
        pt.add_argument("file", type=Path)
        pt.add_argument("--queue-root", type=Path)
        pt.add_argument("--json", action="store_true")

    notes = bp.add_parser("review-notes", help="add the reviewer's Markdown section from stdin to the delivery ledger")
    notes.add_argument("file", type=Path)
    notes.add_argument("--run", required=True, help="the reviewer run name")
    notes.add_argument("--json", action="store_true")

    dv = bp.add_parser("deliver", help="idempotently deliver a runtime/result/changelog JSON event into a durable brief")
    dv.add_argument("file", type=Path)
    dv.add_argument("--event", type=Path, required=True)
    dv.add_argument("--output", "-o", type=Path)
    dv.add_argument("--json", action="store_true")

    sy = bp.add_parser("sync-entry", help="sync one admitted queue entry's durable brief with its latest run/result state")
    sy.add_argument("name")
    sy.add_argument("--output", "-o", type=Path)
    sy.add_argument("--queue-root", type=Path)
    sy.add_argument("--json", action="store_true")


def _load_or_reconstruct(root: Path, target: str, *, queue_root: Path | None = None,
                         include_git_history: bool = True, git_rev: str | None = None) -> dict:
    p = Path(target).expanduser()
    if not git_rev and p.is_file():
        raw = p.read_text()
        if durable_brief.is_durable_text(raw):
            return durable_brief.parse(raw, strict=True, root=root)
    return reconstruct(root, target, queue_root=queue_root, include_git_history=include_git_history, at_git_rev=git_rev)


def _format_inspect_text(doc: dict) -> str:
    h = doc["header"]
    ident = doc["definition"]["identity"]
    phases = doc["definition"]["settings"]["phases"]
    ex = doc["definition"]["settings"]["execution"]
    res = doc["delivery"].get("results") or {}
    lines = [
        f"briefId:          {h['briefId']}",
        f"format:           {h['format']} ({h['recordKind']})",
        f"revision:         {h['revision']} (predecessor: {h.get('predecessor') or 'none'})",
        f"definitionSha256: {h['definitionSha256']}",
        f"family:           {(ident.get('family') or {}).get('key') or 'none'}",
        f"lineage:          {(ident.get('lineage') or {}).get('kind')}",
        f"workspace:        {ex.get('workspace')} · memory: {ex.get('memory')} · cycles: {ex.get('cycles')} · holdAfter: {ex.get('holdAfter')}",
        f"earlySetup:       {ex.get('earlySetup', 'no')}",
    ]
    for pname in ("generate", "setup", "domain", "review"):
        pdoc = phases[pname]
        if pdoc.get("enabled"):
            lines.append(f"  {pname:8s}  {pdoc.get('client')} / {pdoc.get('model')} ({pdoc.get('effort')}) · session={pdoc.get('session')}")
        else:
            lines.append(f"  {pname:8s}  inactive")
    if final := next((r for r in reversed(doc["delivery"].get("runs") or []) if r.get("phase") == "final"), None):
        lines.append(f"  final     {final.get('runId')} · original domain session · {final.get('status')}")
    lines.append(f"runs:             {len(doc['delivery'].get('runs') or [])} · changelog entries: {len(doc['delivery'].get('changelog') or [])}")
    lines.append(f"results:          {res.get('status')} — {res.get('summary')}")
    return "\n".join(lines)


def _resolve_brief_file(root: Path, path: Path) -> Path:
    p = path.expanduser()
    if p.is_absolute():
        return p
    if (root / p).is_file():
        return root / p
    if p.is_file():
        return p.resolve()
    return root / p


def execute(root: Path, args: argparse.Namespace) -> dict:
    op = args.brief_op
    qroot = getattr(args, "queue_root", None)
    home = _watcher_home(root, qroot)

    if op == "inspect":
        doc = _load_or_reconstruct(root, args.target, queue_root=qroot)
        summary = {
            "header": doc["header"],
            "identity": doc["definition"]["identity"],
            "settings": doc["definition"]["settings"],
            "prompts": {k: {fk: fv for fk, fv in v.items() if fk not in ("first", "continue")} for k, v in (doc["definition"].get("prompts") or {}).items()},
            "members": doc["definition"].get("members") or {},
            "wholeBrief": doc["definition"].get("wholeBrief") or {},
            "dependencies": doc["definition"].get("dependencies") or {},
            "runtimeRules": doc["definition"].get("runtimeRules") or {},
            "withheld": doc["definition"].get("withheld") or [],
            "delivery": doc["delivery"],
            "sideEffects": "none",
        }
        if not args.json:
            print(_format_inspect_text(doc))
            return summary
        return summary

    if op == "diff":
        if args.from_rev and args.to_rev:
            left_doc = reconstruct(root, args.left, queue_root=qroot, include_git_history=False, at_git_rev=args.from_rev)
            right_doc = reconstruct(root, args.left, queue_root=qroot, include_git_history=False, at_git_rev=args.to_rev)
        else:
            if not args.right:
                raise durable_brief.Problem("diff requires two files or --from-rev and --to-rev")
            left_doc = _load_or_reconstruct(root, args.left, queue_root=qroot)
            right_doc = _load_or_reconstruct(root, args.right, queue_root=qroot)
        result = durable_brief.diff_docs(left_doc, right_doc)
        if not args.json:
            print(f"{result['briefId']}: rev {result['fromRevision']} ({result['fromSha256'][:12]}) -> rev {result['toRevision']} ({result['toSha256'][:12]})")
            for ch in result["fieldChanges"]:
                print(f"  {ch['field']}: {ch['before']!r} -> {ch['after']!r}")
            if result["bodyDiff"]:
                print("\n".join(result["bodyDiff"]))
        return result

    if op == "preview-migrate":
        doc = reconstruct(
            root,
            args.target,
            queue_root=qroot,
            include_git_history=not args.no_git_history,
            at_git_rev=args.git_rev,
        )
        out = {
            "preview": True,
            "sideEffects": "none",
            "header": doc["header"],
            "definitionSha256": doc["definitionSha256"],
            "definition": doc["definition"],
            "delivery": doc["delivery"],
        }
        if not args.json:
            print(_format_inspect_text(doc))
        return out

    if op == "export":
        doc = _load_or_reconstruct(
            root,
            args.target,
            queue_root=qroot,
            include_git_history=not args.no_git_history,
            git_rev=args.git_rev,
        )
        if args.bootstrap_note:
            doc, _ = durable_brief.deliver_event(doc, {
                "eventId": f"bootstrap-{durable_brief.sha256_bytes(args.bootstrap_note.encode())[:12]}",
                "kind": "result-recorded",
                "at": durable_brief.now_utc(),
                "actor": queue_state.who(single_run.person_at_terminal),
                "changelogKind": "bootstrap-recovery",
                "reason": args.bootstrap_note,
                "recordChangelog": True,
                "payload": {"bootstrapRecovered": True, "caveats": [f"Bootstrap recovery: {args.bootstrap_note}"]},
            })
        if args.shareable:
            doc = durable_brief.to_shareable(
                doc,
                root=root,
                withhold_prompts=not args.keep_prompts,
                withhold_sessions=not args.keep_sessions,
                embargoed_terms=args.embargo,
            )
        dest = args.output.expanduser()
        if not dest.is_absolute():
            dest = root / dest
        durable_brief.write_atomic(dest, doc["raw"])
        return {
            "exported": str(dest),
            "briefId": doc["header"]["briefId"],
            "revision": doc["header"]["revision"],
            "definitionSha256": doc["definitionSha256"],
            "recordKind": doc["header"]["recordKind"],
            "withheldCount": len(doc["definition"].get("withheld") or []),
        }

    if op == "amend":
        src = args.file.expanduser()
        if not src.is_absolute():
            src = root / src
        cur = durable_brief.parse(src.read_text(), strict=True, root=root)
        if cur["kind"] != "durable":
            raise durable_brief.Problem(f"{args.file} is not a durable-brief/v1 file; migrate/export it first")
        updates = queue_settings.settings(args.settings) if args.settings else None
        new_body = args.body_file.expanduser().read_text() if args.body_file else None
        prompt_upd = {}
        if args.prompt_first:
            prompt_upd.setdefault("domain", {})["inlineFirst"] = args.prompt_first.expanduser().read_text()
        if args.prompt_continue:
            prompt_upd.setdefault("domain", {})["inlineContinue"] = args.prompt_continue.expanduser().read_text()
        reconcile = None
        if args.reconcile_base:
            rpath = args.reconcile_base.expanduser()
            if not rpath.is_absolute():
                rpath = root / rpath
            reconcile = durable_brief.parse(rpath.read_text(), strict=True, root=root)
        amended = durable_brief.amend(
            cur,
            expected=args.expected or cur["definitionSha256"],
            actor=queue_state.who(single_run.person_at_terminal),
            reason=args.reason,
            kind=args.kind,
            body=new_body,
            settings_updates=updates,
            prompt_updates=prompt_upd or None,
            root=root,
            reconcile_base=reconcile,
        )
        diff = durable_brief.diff_docs(cur, amended)
        if not args.preview:
            dest = (args.output.expanduser() if args.output else src)
            if not dest.is_absolute():
                dest = root / dest
            durable_brief.write_atomic(dest, amended["raw"])
        return {
            "preview": args.preview,
            "briefId": amended["header"]["briefId"],
            "fromRevision": cur["header"]["revision"],
            "toRevision": amended["header"]["revision"],
            "fromSha256": cur["definitionSha256"],
            "toSha256": amended["definitionSha256"],
            "diff": diff,
        }

    if op == "adopt-defaults":
        src = args.file.expanduser()
        if not src.is_absolute():
            src = root / src
        cur = durable_brief.parse(src.read_text(), strict=True, root=root)
        if cur["kind"] != "durable":
            raise durable_brief.Problem(f"{args.file} is not a durable-brief/v1 file")
        qdata = _read_queue_safe(home)
        amended, report = durable_brief.adopt_defaults(
            cur,
            queue_data=qdata,
            root=root,
            actor=queue_state.who(single_run.person_at_terminal),
            reason=args.reason,
            preview=args.preview,
            include_explicit=args.include_explicit,
        )
        if not args.preview and report["hasChanges"]:
            dest = (args.output.expanduser() if args.output else src)
            if not dest.is_absolute():
                dest = root / dest
            durable_brief.write_atomic(dest, amended["raw"])
        return report

    if op == "rebind":
        src = args.file.expanduser()
        if not src.is_absolute():
            src = root / src
        cur = durable_brief.parse(src.read_text(), strict=True, root=root)
        if cur["kind"] != "durable":
            raise durable_brief.Problem(f"{args.file} is not a durable-brief/v1 file")
        updates = {}
        for attr, key in (
            ("session", "session"),
            ("review_session", "reviewSession"),
            ("generate_session", "generateSession"),
            ("workspace", "workspace"),
            ("client", "client"),
            ("model", "model"),
            ("effort", "effort"),
        ):
            val = getattr(args, attr, None)
            if val is not None:
                updates[key] = val
        if not updates:
            raise durable_brief.Problem("rebind requires at least one setting (--session, --workspace, --client, --model, --effort, ...)")
        amended = durable_brief.amend(
            cur,
            expected=cur["definitionSha256"],
            actor=queue_state.who(single_run.person_at_terminal),
            reason=args.reason,
            kind="rebinding",
            settings_updates=updates,
            origin_label="rebinding",
            root=root,
        )
        dest = (args.output.expanduser() if args.output else src)
        if not dest.is_absolute():
            dest = root / dest
        durable_brief.write_atomic(dest, amended["raw"])
        return {
            "rebound": updates,
            "briefId": amended["header"]["briefId"],
            "revision": amended["header"]["revision"],
            "definitionSha256": amended["definitionSha256"],
            "predecessor": cur["definitionSha256"],
        }

    if op in ("portability", "import-preview"):
        src = _resolve_brief_file(root, args.file)
        doc = durable_brief.parse(src.read_text(), strict=True, root=root)
        if doc["kind"] != "durable":
            doc = reconstruct(root, str(src), queue_root=qroot)
        qdata = _read_queue_safe(home)
        result = durable_brief.portability_check(doc, root, queue_data=qdata)
        if not args.json:
            print(f"{result['briefId']} rev {result['revision']} ({result['definitionSha256'][:12]}) · portable={result['portable']} · sideEffects=none")
            for pname, pinfo in result["phases"].items():
                print(f"  {pname:8s}  state={pinfo.get('state')} session={pinfo.get('sessionStatus', '—')}")
            for m in result["missingPrerequisites"]:
                print(f"  MISSING [{m['kind']}] ({m['phase']}): {m['detail']} -> {m['rebindHint']}")
        return result

    if op == "review-notes":
        src = root / args.file.expanduser()
        if not run_record.NAME.fullmatch(args.run) or not durable_brief.is_durable_text(src.read_text()):
            raise durable_brief.Problem("review-notes needs a durable brief and a reviewer run name")
        notes = sys.stdin.read().strip()
        if run_record.review_notes_of(notes) != notes:
            raise durable_brief.Problem(f"provide one nonempty {run_record.REVIEW_SECTION} section on stdin")
        return {"reviewRun": args.run, "applied": record_review_notes_on_file(src, args.run, notes)}

    if op == "deliver":
        src = args.file.expanduser()
        if not src.is_absolute():
            src = root / src
        cur = durable_brief.parse(src.read_text(), strict=True, root=root)
        if cur["kind"] != "durable":
            raise durable_brief.Problem(f"{args.file} is not a durable-brief/v1 file")
        event = json.loads(args.event.expanduser().read_text())
        updated, applied = durable_brief.deliver_event(cur, event)
        if applied:
            dest = (args.output.expanduser() if args.output else src)
            if not dest.is_absolute():
                dest = root / dest
            durable_brief.write_atomic(dest, updated["raw"])
        return {
            "briefId": updated["header"]["briefId"],
            "definitionSha256": updated["definitionSha256"],
            "eventId": event.get("eventId"),
            "applied": applied,
        }

    if op == "sync-entry":
        qdata = _read_queue_safe(home)
        entry = _find_entry(qdata, args.name)
        if not entry:
            raise durable_brief.Problem(f"no queue entry named {args.name!r}")
        copy_rel = entry.get("copy")
        if not copy_rel or not (root / copy_rel).is_file():
            raise durable_brief.Problem(f"entry {args.name!r} has no readable copy at {copy_rel!r}")
        raw = (root / copy_rel).read_text()
        if durable_brief.is_durable_text(raw):
            doc = durable_brief.parse(raw, strict=True, root=root)
            runs_list, bindings_list = _collect_run_records(home, root, entry)
            changed_any = False
            for b in bindings_list:
                ev_id = "sync-bind-" + hashlib.sha256(durable_brief.canonical_json_bytes([b.get("phase"), b.get("run"), b.get("attempt"), b.get("state"), b.get("landedRevision")])).hexdigest()[:14]
                doc, ch = durable_brief.deliver_event(doc, {"eventId": ev_id, "kind": "runtime-binding", "at": durable_brief.now_utc(), "recordChangelog": False, "payload": b})
                changed_any = changed_any or ch
            for r in runs_list:
                ev_id = "sync-run-" + hashlib.sha256(durable_brief.canonical_json_bytes([r.get("runId"), r.get("phase"), r.get("attempt"), r.get("status"), r.get("landedRevision")])).hexdigest()[:14]
                doc, ch = durable_brief.deliver_event(doc, {"eventId": ev_id, "kind": "run-recorded", "at": r.get("startedAt") or durable_brief.now_utc(), "recordChangelog": False, "payload": r})
                changed_any = changed_any or ch
        else:
            doc = reconstruct(root, args.name, queue_root=qroot)
            changed_any = True
        dest = (args.output.expanduser() if args.output else root / copy_rel)
        if not dest.is_absolute():
            dest = root / dest
        if changed_any or args.output:
            durable_brief.write_atomic(dest, doc["raw"])
        return {
            "synced": str(dest),
            "briefId": doc["header"]["briefId"],
            "revision": doc["header"]["revision"],
            "definitionSha256": doc["definitionSha256"],
            "changed": changed_any,
        }

    raise durable_brief.Problem(f"unknown brief command {op!r}")


def cli(root: Path, args: argparse.Namespace) -> None:
    result = execute(root, args)
    if getattr(args, "json", False) or args.brief_op not in ("inspect", "diff", "preview-migrate", "portability", "import-preview"):
        print(json.dumps(result, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None, root: Path = REPO) -> int:
    ap = argparse.ArgumentParser(description="Inspect, diff, amend, export and preview durable brief records.")
    ap.add_argument("--root", type=Path, help=argparse.SUPPRESS)
    sub = ap.add_subparsers(dest="command", required=True)
    parser(sub)
    # Allow invoking subcommands directly without repeating `brief`
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if raw_argv and raw_argv[0] not in ("brief", "-h", "--help", "--root"):
        raw_argv = ["brief", *raw_argv]
    args = ap.parse_args(raw_argv)
    resolved_root = (args.root or root).resolve()
    try:
        cli(resolved_root, args)
    except (durable_brief.Problem, queue_settings.Problem, single_run.Problem, OSError, ValueError) as exc:
        print(f"brief_records.py: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
