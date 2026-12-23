"""Numbered proof obligations, keeping the route's last answer apart from later evidence."""
from __future__ import annotations

from collections import defaultdict
import json
import os
from pathlib import Path
import struct
import sys

from factory.landing import changes

if changes.TOOLS not in sys.path:
    sys.path.insert(0, changes.TOOLS)
import accept  # noqa: E402
from targets import (array_induction, claim_history, finite_check, monitor_histories,  # noqa: E402
                     native_selectors, original_witness, schedule_reduction,
                     sidecar, stream_evidence, workflow, workflow_discovery)
from targets.interfaces import Unsupported  # noqa: E402


def qualified(receipt):
    """Apply the ordinary handoff's non-vacuity and independent replay requirements."""
    if not receipt["taskInputsCurrent"] or receipt["execution"] != "completed" or receipt["vacuous"] is not False:
        return False
    replay = receipt["replay"] or {}
    return receipt["conclusion"] == "established" or (
        receipt["conclusion"] == "refuted" and replay.get("by") == "jvm" and replay.get("reproduced") is True)


def classify(row):
    """Compute the best *formal* answer. The raw route and finite records stay visible."""
    supports = [x for x in row["results"] if x["status"] in changes.ANSWERS]
    answers = {x["status"] for x in supports if x["scope"] == "original"}
    finite = {x["status"] for x in supports if x["scope"] == "finite"}
    row["formal"] = claim_history.disposition(answers)
    row["finite"] = claim_history.disposition(finite)
    if len(answers) > 1 or len(finite) > 1:
        row["formal"] = "disputed"
        return "reconcile", "Conflicting retained answers require an audit."
    if answers == {"refuted"} and finite == {"established"} and any(
            x["scope"] == "original" and x.get("method") == "original JVM startup witness"
            and x.get("vmOptions") for x in supports):
        return "decided", "A startup witness refutes the general claim outside the finite JVM configuration."
    if len(answers | finite) > 1:
        row["formal"] = "disputed"
        return "reconcile", "Incompatible answers. Check the guards, deployments and witnesses before reuse."
    if row["expected"] == "unresolved":
        if row["expectedRefusalMatched"] and not answers and not finite:
            return "control", "The checker refused the registered negative control as expected."
        return "reconcile", "Check the expected refusal against the recorded result."
    if answers:
        return "decided", "A decision is recorded at the registered scope. Retain its stated assumptions."
    if any(x["scope"] == "conditional" for x in supports):
        return "conditional", "Discharge the additional premise before claiming the original scope."
    if row["route"] in changes.ANSWERS:
        return "reconcile", "The route verdict lacks a current non-vacuous proof or independent JVM replay."
    if row["blocker"]:
        return "capability", "Resolve the recorded blocker before repeating this question."
    if finite:
        return "strengthen", "The finite domain has an answer. A separate symbolic check is still an option."
    return "reconcile", "Find a matching qualified receipt or determine the first missing input."


def associated(folder, target, plan):
    """These records bind to the same inputs but answer distinct questions."""
    for contract in array_induction.evidence(folder, target, plan.task):
        yield {"method": "array induction", **contract}
    for contract in monitor_histories.evidence(folder, target, plan):
        yield {"method": "monitor histories", **contract}
    if spec := target.get("scheduleReduction"):
        if reduction := schedule_reduction.evidence(folder, plan, spec):
            yield {"method": "schedule reduction", **reduction}


def _finite_evidence(folder, plan, batches, cache, inputs_key):
    if not batches:
        return []
    if cache is None:
        return finite_check.evidence(folder, plan, batches)
    folder = Path(folder).resolve()
    found, seen = [], set()
    validated = cache.setdefault("finite_validated", {})
    identities = cache.setdefault("claim_identities", {})
    id_key = (str(folder), plan.task, plan.claim["key"], inputs_key)
    for path, batch, _, _ in batches:
        item = next((r for r in batch["completed"] if r["task"] == plan.task), None)
        if item is None:
            continue
        file = path.parent / (plan.task + ".json")
        identity = (batch["id"], item["sha256"])
        if identity in seen:
            continue
        proof = {"batch": batch["id"], "retryOf": batch["retryOf"], "receipt": os.path.relpath(file, folder)}
        try:
            if workflow.file_sha256(file) != item["sha256"]:
                raise ValueError("receipt digest differs")
            seen.add(identity)
            v_key = (str(file.resolve()), plan.task, plan.claim["key"], inputs_key)
            record = validated.get(v_key)
            cached = record is not None
            if not cached:
                record = json.loads(file.read_text())
            if record.get("reason"):
                proof["recordedReason"] = record["reason"]
            if id_key not in identities:
                identities[id_key] = finite_check.claim_identity(plan)
            if batch["claims"][plan.task] != identities[id_key]:
                raise ValueError("the recorded claim or source binding differs")
            if not cached:
                finite_check.validate_record(plan, record)
                validated[v_key] = record
            proof.update(status=record["status"], inputs=record.get("inputs"), differences=record.get("differences"), scope=batch["scope"])
            if record.get("reason"):
                proof["reason"] = record["reason"]
        except (KeyError, TypeError, ValueError, OSError, StopIteration) as error:
            proof.update(status="ineligible", reason=str(error))
        found.append(proof)
    return sorted(found, key=lambda r: r["batch"])


def _native_selector_evidence(folder, plan, cache, inputs_key):
    if cache is None:
        return native_selectors.evidence(folder, plan, [(folder, None)])
    folder = Path(folder).resolve()
    accepted, seen = [], set()
    ns_cache = cache.setdefault("native_selectors", {})
    for path in sorted((folder / "records/native-selectors").glob(f"*/*/tasks/{plan.task}/result.json")):
        signature = (path.parents[2].name, workflow.file_sha256(path))
        if signature in seen:
            continue
        seen.add(signature)
        ns_key = (str(path.resolve()), plan.task, plan.claim["key"], inputs_key)
        try:
            if ns_key in ns_cache:
                checked = ns_cache[ns_key]
            else:
                checked = native_selectors.validate_result(folder, plan, path)
                ns_cache[ns_key] = checked
            accepted.append(checked)
        except (OSError, IndexError, ValueError, KeyError, TypeError, struct.error) as exc:
            accepted.append({"status": "ineligible", "record": os.path.relpath(path, folder), "firstBlocker": str(exc)})
    return sorted(accepted, key=lambda record: Path(record["record"]).parents[2].name)


def supplementary(folder, plan, batches, cache=None, inputs_key=None):
    """Use the existing validators on local retained evidence. Never invoke a checker."""
    lead = folder.relative_to(folder.parent.parent)
    for entry in _finite_evidence(folder, plan, batches, cache, inputs_key):
        yield {**entry, "method": "exhaustive JVM", "scope": "finite",
               "source": str(lead / entry["receipt"])}
    if (folder / "records/native-selectors").is_dir():
        for entry in _native_selector_evidence(folder, plan, cache, inputs_key):
            yield {**entry, "method": "native selectors", "scope": "original",
                   "source": str(lead / entry["record"])}
    for entry in original_witness.evidence(folder, plan):
        yield {**entry, "method": "original JVM witness", "scope": "original",
               "source": str(lead / entry["file"])}
    if (folder / "records/stream-evidence.json").is_file():
        stream = stream_evidence.handoff(folder, plan, plan.task)
        if stream:
            label = stream["status"]
            status, scope = "open", "related"
            if label.startswith("refuted on original JVM at selector "):
                status, scope = "refuted", "original"
            elif label == "bounded caller established by released bytecode transitions":
                status, scope = "established", "conditional"
            elif label == "covered on the finite original JVM domain":
                status, scope = "established", "finite"
            yield {"status": status, "scope": scope, "method": label, "firstBlocker": stream["reason"],
                   "source": stream.get("comparison", str(lead / "records/stream-evidence.json")),
                   "review": stream.get("review")}


def task_row(folder, example, target, task, task_attempts, batches, source, campaigns,
             plan=None, inputs_key=None, cache=None):
    number, name = example["id"], task["id"]
    root = folder.parent.parent
    base = folder.relative_to(root)
    if plan is None:
        plan = workflow.plan_task(folder, example, target, name)
    if isinstance(plan, Unsupported):
        raise ValueError(plan.describe())
    key = workflow.inputs_key(plan) if inputs_key is None else inputs_key
    current_attempts = [a for a in task_attempts if not a["problem"] and a["inputsKey"] == key]
    current = current_attempts[-1] if current_attempts else {}
    route = current.get("status")
    beside = changes.beside(root, number, name, task["besideRoute"], source) if task.get("besideRoute") else None
    answer = changes.answer({"status": route, "beside": beside})
    raw = ("ordinary" if route in changes.ANSWERS else "beside" if answer else
           "left open" if route else "no answer")
    history = claim_history.receipt_history(folder, plan, task_attempts) if task_attempts else []
    results = []
    current_blockers = []
    for entry in history:
        entry["path"] = str(base / entry["path"])
        if entry["taskInputsCurrent"] and entry["firstBlocker"]:
            current_blockers.append(entry["firstBlocker"])
        if qualified(entry):
            results.append({"method": "ordinary", "scope": "original", "source": entry["path"],
                            "status": entry["conclusion"]})
    blockers = list(reversed(current_blockers))
    if beside and beside["confirmed"]:
        ref = accept.layout.find_result(root, beside["job"])
        results.append({"method": "beside", "scope": "original", "status": beside["answer"],
                        "source": str(ref.relative_to(root) / "result.json")})
    results.extend(supplementary(folder, plan, batches, cache, key))
    for related in campaigns.get((number, name), []):
        # A scorecard can point back to the same selector proof or finite receipt.
        duplicate = next((r for r in results if r["source"] == related.get("receipt")
                          and (r["scope"], r["status"]) == (related["scope"], related["status"])), None)
        if duplicate:
            duplicate["scorecard"] = related["source"]
        else:
            results.append(related)
    gaps = [b for b in ((target.get("handoff") or {}).get("blockers") or [])
            if b.get("task") in (name, None) and b.get("observed")]
    gap_info = workflow_discovery.gaps(folder, {"handoff": {"blockers": gaps}})
    blockers.extend(b["summary"] for b in gaps)
    blockers.extend(r["firstBlocker"] for r in results if r.get("firstBlocker"))
    evidence = [str(base / plan.claim["file"])] if plan.claim.get("file") else []
    evidence.extend(str(base / b["packet"]) for b in gaps if b.get("packet"))
    evidence.extend(r[k] for r in results for k in ("source", "scorecard") if r.get(k))
    evidence.extend(r["receipt"] for r in results
                    if isinstance(r.get("receipt"), str) and r["receipt"].startswith(("examples/", "verification/")))
    evidence.extend(r["path"] for r in history)
    identity = target["identity"]
    row = {
        "id": f"target:{number}:{name}", "source": str(base / "target.json"), "example": number,
        "url": (example.get("source") or {}).get("url"), "repository": target["history"].get("repository"),
        "family": identity["family"], "claim": name, "kind": task["kind"], "role": identity["role"],
        "revisions": {r: target["history"]["revisions"][r] for r in plan.revisions},
        "statement": plan.claim.get("statement") or task["target"], "entry": task["target"],
        "registration": plan.claim, "inputsKey": key, "engine": plan.engine,
        "artifacts": list(plan.artifacts), "expected": task["expected"], "route": route, "routeClass": raw,
        "expectedRefusalMatched": route == "unresolved" and current.get("expectation") == "yes",
        "beside": beside, "associated": list(associated(folder, target, plan)), "history": history, "results": results, "open": raw == "left open",
        "blocker": next(iter(blockers), None), "gapIds": gap_info["gapIds"],
        "findings": sorted({b["finding"] for b in gaps if b.get("finding")}),
        "evidence": sorted(set(evidence)),
    }
    if current:
        binding = json.loads((folder / current["path"]).read_bytes())["claim"]["target"]
        row["binding"] = {k: binding[k] for k in ("dependencies", "jdks", "scopes") if k in binding}
    row["disposition"], row["reason"] = classify(row)
    if row["associated"] and row["disposition"] == "reconcile":
        row["reason"] = "Compare the associated contract's entry and assumptions with the original registration."
    return row


def collect(root: Path, issues: list[str], campaigns, cache=None):
    rows = []
    catalogue = []
    source = accept.Source(root)
    plans = cache.setdefault("plans", {}) if cache is not None else {}
    keys = cache.setdefault("inputs_keys", {}) if cache is not None else {}
    added_path = changes.TOOLS not in sys.path
    if added_path:
        sys.path.insert(0, changes.TOOLS)
    try:
        for file in sorted((root / "examples").glob("[0-9][0-9][0-9]-*/target.json")):
            folder = file.parent
            rel = str(file.relative_to(root))
            try:
                example = json.loads((folder / "example.json").read_bytes())
                target = sidecar.load(folder, example)
                if not target["tasks"]:
                    catalogue.append(rel)
                    continue
                attempts = workflow.attempts(folder)
                issues.extend(f"{rel}: unreadable receipt {a['path']}" for a in attempts if a["problem"])
                by_task = defaultdict(list)
                for attempt in attempts:
                    by_task[attempt["task"]].append(attempt)
                batches = []
                for path in sorted((folder / "records/finite-proofs").glob("*/batch.json")):
                    batch = json.loads(path.read_bytes())
                    if isinstance(batch, dict) and batch.get("schema") == "finite-jvm-batch/v1" and batch.get("id") == path.parent.name:
                        batches.append((path, batch, folder, None))
                resolved = str(folder.resolve())
                for task in target["tasks"]:
                    if task["kind"] == "replay":
                        continue
                    try:
                        name = task["id"]
                        slot = (resolved, name)
                        if slot not in plans:
                            plans[slot] = workflow.plan_task(folder, example, target, name)
                        plan = plans[slot]
                        if isinstance(plan, Unsupported):
                            raise ValueError(plan.describe())
                        if slot not in keys:
                            keys[slot] = workflow.inputs_key(plan)
                        rows.append(task_row(folder, example, target, task, by_task[name], batches,
                                             source, campaigns, plan=plan, inputs_key=keys[slot], cache=cache))
                    except (OSError, TypeError, ValueError, KeyError, AttributeError) as exc:
                        issues.append(f"{rel} {task['id']}: {exc}")
            except (OSError, TypeError, ValueError, KeyError, AttributeError) as exc:
                issues.append(f"{rel}: {exc}")
    finally:
        if added_path and changes.TOOLS in sys.path:
            sys.path.remove(changes.TOOLS)
    return rows, catalogue
