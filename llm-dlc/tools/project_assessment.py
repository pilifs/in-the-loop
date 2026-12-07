"""Requalify explicitly requested prior evidence after freezing a new source-routing decision."""
from __future__ import annotations

from collections import Counter
from pathlib import Path
import json
import os
import re
import subprocess

import project_pr
import project_routing
from project_evidence import digest, load, within


def original_bytes(root, revision, path):
    if not re.fullmatch("[a-f0-9]{40}", revision):
        raise project_pr.Problem("evidence reuse needs the full immutable repository commit")
    source = subprocess.run(["git", "-C", str(root), "cat-file", "blob", revision + ":" + path.as_posix()],
                            capture_output=True)
    if source.returncode:
        raise project_pr.Problem(f"prior evidence is unavailable at {revision[:12]} in {path}")
    return source.stdout


def baseline(root, pair, revision):
    source_dir = project_pr.folder({k:v for k,v in pair.items() if k != "assessment"})
    def read(name):
        return original_bytes(root, revision, source_dir / name)
    old = json.loads(read("comparison.json"))
    if any(old.get(k) != pair.get(k) for k in ("url", "before", "after", "kind")):
        raise project_pr.Problem("the requested evidence does not belong to both pinned revisions")
    plan, report = read("plan.json"), read("review.json")
    if json.loads(report).get("state") != "reported":
        raise project_pr.Problem("the selected generation has no completed evidence review")
    return source_dir, old, json.loads(plan), json.loads(report), {"commit": revision, "case": str(source_dir),
                      "planSha256": digest(plan), "reviewSha256": digest(report)}


def recover_inputs(root, pair, revision):
    """Restore missing collector inputs for explicitly selected evidence on another repository line."""
    import immutable
    case, old, plan, _, _ = baseline(root, pair, revision)
    batch = plan.get("verificationBatch", {"name":old["entry"] + "-proof"})
    batch_path = within(root / "verification/batches", batch["name"] + ".json").relative_to(root)
    listing = subprocess.check_output(["git", "-C", str(root), "ls-tree", "-r", "-z", revision, "--",
                                       case.as_posix(), batch_path.as_posix()])
    restored = []
    for entry in listing.split(b"\0"):
        if not entry:
            continue
        header, name = entry.split(b"\t", 1)
        path = Path(os.fsdecode(name))
        if path != batch_path:
            rel = path.relative_to(case)
            if rel.parts[0] not in ("public", "plan.json", "handoff.json", "caller-target.json", "routing.json",
                                    "routing-before.json", "routing-correction.json"):
                continue
        target = within(root, path)
        if target.exists():
            continue
        if header.split()[:2] != [b"100644", b"blob"]:
            raise project_pr.Problem(f"inspect the original input's file type before restoring {path}")
        if immutable.publish(target, original_bytes(root, revision, path)):
            restored.append(str(path))
    return restored


def subject_for(routing):
    subjects = routing["rows"]
    if any(row["decision"] == "open" for row in subjects):
        return None
    runtime = [r for r in subjects if r["subject"] == "shipped-runtime"]
    distinct = {r["subject"] for r in subjects}
    if len(runtime) == 1:
        return runtime[0]
    if len(distinct) == 1 and len(subjects) == 1:
        return subjects[0]
    return None


def population(claim):
    if claim.get("briefId"):
        return "original"
    return "general" if claim["role"] == "Formal obligation" else "supplemental"


def register(root, pair, decision, revision):
    if not decision["complete"] or decision["decision"] == "open":
        raise project_pr.Problem(project_routing.behavioral_stop(decision, None))
    prior_dir, old, saved, _, identity = baseline(root, pair, revision)
    if decision["decision"] == "scope":
        plan = project_routing.source_plan(pair, decision)
    else:
        if old.get("routingSha256"):
            prior = json.loads(original_bytes(root, revision, prior_dir / "routing.json"))
            if project_routing.digest(prior) != old["routingSha256"]:
                raise project_pr.Problem("the original plan's pinned routing digest differs")
            rows = {r["id"]: r for r in decision["rows"]}
            retained = {r["id"] for r in prior["rows"] if rows.get(r["id"]) == r}
            claims = [{**q, "subjectId": q["subjectId"] if q.get("subjectId") in retained else None}
                      for q in saved["claims"]]
        else:
            subject = subject_for(decision)
            claims = [{**q, "subjectId": subject["id"] if subject else None} for q in saved["claims"]]
        plan = {"schema": "project-review-plan/v1", "url": pair["url"], "revisions": decision["revisions"],
                "assessment": pair["assessment"], "routingSha256": pair["routingSha256"],
                "summary": saved["summary"], "claims": claims, "questions": saved.get("questions", []),
                "route": {"kind": "reviewed-evidence"}}
    return {**plan, "reuse": identity}


def evidence_class(subject):
    return {"shipped-runtime": "finite original JVM", "published-test-tooling": "published test oracle",
            "repository-test": "test invocation", "documentation": "optional contract audit",
            "ci-build": "configuration check", "shipped-resource": "packaged resource check",
            "runtime-deployment": "downstream runtime observation"}.get(subject, "unknown")


def primary_outcome(questions, covered="established"):
    verdicts = {q["verdict"] for q in questions if q["role"].lower() == "intent"}
    if verdicts == {"established"}:
        return covered
    if verdicts == {"refuted"}:
        return "refuted"
    return "partial" if "established" in verdicts else "open"


def question_result(claim, subject, old_dir, directory):
    def link(path):
        return os.path.relpath(within(old_dir, path), directory)
    formal = {}
    sides = {}
    for side, row in claim["sides"].items():
        receipt = row.get("receipt")
        sides[side] = {"outcome": row["conclusion"], "receipt": link(receipt) if receipt else None,
                       **({"observed":row["observation"]} if "observation" in row else {})}
        if row.get("admissionReceipt"):
            sides[side]["admissionReceipt"] = link(row["admissionReceipt"])
        qualified = row.get("targetQualification", {})
        if qualified:
            formal[side] = {k:qualified[k] for k in ("status", "bounds", "assume", "assert", "checkedEntry", "jdk", "firstOperation") if k in qualified}
            formal[side]["receipt"] = link(qualified["receipt"])
        elif row["kind"] in ("formal proof", "qualified counterexample"):
            formal[side] = {"status": "established" if row["kind"] == "formal proof" else "refuted",
                            "bounds": row["bounds"], "assume": row["assume"], "assert": row["assert"],
                            "checkedEntry":row.get("checkedEntry"), "jdk":row.get("jdk"), "receipt": link(receipt)}
    paired = claim.get("paired", {})
    verdict = paired.get("status", "open")
    if verdict not in ("established", "refuted", "open"):
        verdict = "open"
    expected = claim.get("expected") or {}
    relation = ("supporting control" if claim["role"].lower() == "control" else
                "existing documented contract" if subject == "documentation" else
                "predicted preservation" if expected and expected.get("parent") == expected.get("fix") else
                "predicted difference" if set(expected) == {"parent","fix"} else "unmeasured")
    evidence = evidence_class(subject) if any(s["receipt"] for s in sides.values()) or paired else "unmeasured"
    if formal and "formal obligation" in claim["role"].lower():
        evidence = "strict bounded bytecode with JVM controls"
        if (not paired and set(formal) == {"parent", "fix"} and
                all(claim["sides"][s].get("targetQualification") and f["status"] in ("established", "refuted")
                    and f.get("receipt") for s, f in formal.items()) and
                all(formal["parent"].get(k) and formal["parent"][k] == formal["fix"].get(k)
                    for k in ("checkedEntry", "assert", "bounds", "jdk")) and
                formal["parent"].get("assume") == formal["fix"].get("assume")):
            relation = "same property on both revisions"
            verdict = "refuted" if any(f["status"] == "refuted" for f in formal.values()) else "established"
    def first_stop(row):
        if target := row.get("targetQualification"):
            return target.get("firstOperation")
        return row.get("blocker") or row.get("checkerBlocker")
    first_operation = paired.get("firstOperation") or next((reason for row in claim["sides"].values()
                                                            if (reason := first_stop(row))), None)
    return {"id": claim["id"], "domain": claim["domain"], "role": claim["role"], "population": population(claim),
            "statement": claim["statement"], "basis": claim["basis"], "falsifier": claim.get("falsifier"),
            "control": claim.get("control"), "subject": subject, "evidenceClass": evidence, "expectedRelation":relation,
            "adverseBehavior":"not adjudicated" if claim["role"].lower() == "remaining defect" else "not asserted",
            "expected": claim.get("expected"), "sides": sides, "verdict": verdict,
            "pairedReceipt": link(paired["receipt"]) if paired.get("receipt") else None, "formal": formal,
            "pairedFormal": paired_formal(claim, formal),
            "firstOperation": first_operation}


def collect(root, pair, plan, routing, view):
    import project_review
    directory = root / project_pr.folder(pair)
    previous, old, _, stored, reference = baseline(root, pair, plan["reuse"]["commit"])
    if reference != plan["reuse"] or plan != register(root, pair, routing, reference["commit"]):
        raise project_pr.Problem("the reuse registration, previous report or domain has changed")
    origin = root / previous
    if digest((origin / "plan.json").read_bytes()) != reference["planSha256"]:
        raise project_pr.Problem("restore the selected original plan before requalifying its receipts")
    reopened = project_review.collect(root, old, view)
    if reopened["state"] != "reported" or reopened["claims"] != stored["claims"]:
        raise project_pr.Problem("the reopened collector evidence does not reproduce the pinned prior claims")
    known = {a["job"]:a for a in stored["attempts"]}
    if {(a["job"], a.get("receiptSha256")) for a in reopened["attempts"]} != {
            (k,v.get("receiptSha256")) for k,v in known.items()}:
        raise project_pr.Problem("the reopened proof attempts differ from the requested original history")
    chosen = subject_for(routing)
    subjects = {r["id"]: r for r in routing["rows"]}
    registered = {q["id"]: q.get("subjectId") for q in plan["claims"]}
    source_only = routing["decision"] == "scope"
    from project_environment import with_control_stops
    stops = {}
    if not source_only:
        for ident, subject_id in registered.items():
            if why := project_routing.behavioral_stop(routing, subjects.get(subject_id)):
                stops[ident] = why
        stops = with_control_stops(plan["claims"], stops)
    prior_qualified = {}
    if old.get("routingSha256"):
        prior_routing = project_routing.checked(origin, old)
        prior_qualified = {q["id"]: q for q in live_summary(reopened, prior_routing)["qualifiedQuestions"]}
    questions = []
    for claim in reopened["claims"]:
        row = chosen if source_only and not prior_qualified else subjects.get(registered.get(claim["id"]))
        subject = row["subject"] if row else "unknown"
        q = question_result(claim, subject, origin, directory)
        if prior_qualified:
            q["population"] = prior_qualified[q["id"]]["population"]
            q["verdict"] = prior_qualified[q["id"]]["verdict"]
            for side, evidence in prior_qualified[q["id"]]["sides"].items():
                if "finiteVerdict" in evidence:
                    q["sides"][side]["finiteVerdict"] = evidence["finiteVerdict"]
        if q["id"] in stops:
            q["priorRoutingEvidence"] = {k: q[k] for k in ("verdict", "sides", "pairedReceipt", "formal", "pairedFormal")}
            q.update(verdict="open", evidenceClass="unmeasured", firstOperation=stops[q["id"]], pairedReceipt=None,
                     pairedFormal=False, formal={}, sides={s: {"outcome": "withheld at routing", "receipt": None,
                                                             "admissionReceipt": "routing.json"} for s in routing["revisions"]})
        questions.append(q)
    if source_only:
        handover = project_routing.source_handoff(directory, pair)
        if load(directory / "handoff.json") != handover:
            raise project_pr.Problem("the source disposition has lost its original handoff")
    elif load(directory / "handoff.json") != {"schema":"project-reuse-handoff/v1","url":pair["url"],
            "assessment":pair["assessment"],"revisions":routing["revisions"],"routingSha256":pair["routingSha256"],
            "reuse":reference,"tasks":[]}:
        raise project_pr.Problem("the evidence handoff belongs to a different assessment")
    outcome = "source scope established" if source_only else primary_outcome(questions)
    formal_sides = Counter()
    for q in questions:
        if q["subject"] == "shipped-runtime" and q["role"].lower() != "control":
            for side,f in q["formal"].items():
                if f["status"] == "established":
                    formal_sides[side] += 1
    documentation_only = source_only and routing["complete"] and all(r["subject"]=="documentation" for r in routing["rows"])
    coverage = {"count":0 if documentation_only else reopened["preservation"].get("changedMethodDenominator"),
                "basis":"complete pinned source difference" if documentation_only else
                        "original deployment inventory" if reopened["preservation"].get("changedMethodDenominator") is not None else "unknown",
                "evidence":"routing.json" if documentation_only else os.path.relpath(origin/"review.json",directory)}
    attempts = [{"job": j["job"], "status": j.get("status"), "receiptSha256": j.get("receiptSha256"),
                 "firstBlocker": j.get("blocker")} for j in reopened["attempts"]]
    return {"schema": "project-pr-review/v1", "state": "reported", "workflow": "Proof Workflow", "kind": pair["kind"],
            "summary": plan["summary"], "url": pair["url"], "revisions": routing["revisions"], "compare": pair["compare"],
            "assessment": pair["assessment"], "routing": routing, "reuse": reference,
            "previousReport": os.path.relpath(root/pair.get("previousReport",previous/"review.md"), directory), "primaryOutcome": outcome,
            "changedExecutableMethods":coverage, "claims": [] if source_only else questions, "priorQuestions": questions if source_only else [],
            "attempts": [], "priorAttempts": attempts, "setup": None, "questions": plan.get("questions", []),
            "limitation": next((q["firstOperation"] for q in questions if q["verdict"] == "open" and q["firstOperation"]),
                               "Only the registered inputs and evidence classes were reviewed."),
            "metrics": {"priorAttempts": len(attempts), "priorFailed": sum(a["status"] != "passed" for a in attempts),
                        "proofAdmissions": 0, "newSetupTasks": 0, "formalProductSides": dict(formal_sides),
                        "pairedProductProofs": sum(1 for q in questions if q["subject"] == "shipped-runtime"
                            and q["role"].lower() != "control" and q["pairedFormal"]),
                        "maintainerQuestions": len(plan.get("questions", []))}}


def protocol_lines(review):
    """Render the abstract result alongside the implementation claims that motivated it."""
    model = review.get("protocolModel")
    if not model:
        return []
    lines = ["", f"**Bounded protocol model — {model['status']}.** {model['statement']}", "", model["domain"], "",
             model["limitation"], "", f"[Model registration]({model['registration']})"]
    if model.get("status") == "established":
        lines += ["", f"TLC checked {len(model['invariants'])} invariants across {model['distinct']} distinct states "
                  f"and reached all {len(model['stateChecks'])} registered controls. "
                  f"[TLC output]({model['output']}) · [Complete state dump]({model['states']})"]
        if cover := model.get("successorCover"):
            lines += ["", f"The independent reader checked {cover['enabledTransitions']} enabled steps across "
                      f"{cover['semanticStates']} protocol states. The per-link entry bound holds for every finite prefix "
                      f"with {cover['actors']} actors, one slot and {cover['poolIdentities']} pool identities. "
                      "The model permits any number of operations. Compiled interference and memory ordering require separate evidence."]
    elif model.get("firstOperation"):
        lines += ["", "First stop — " + model["firstOperation"]]
    if agreement := model.get("originalReadbacks"):
        lines += ["", f"Original JVM comparison — {agreement['status']}. {agreement['scope']} "
                  f"[Registered projection]({agreement['registration']})"]
        if agreement.get("receipt"):
            lines.append(f"[Original JVM readbacks]({agreement['receipt']})")
        if agreement.get("firstOperation"):
            lines.append("First stop — " + agreement["firstOperation"])
    for attempt in model["attempts"]:
        if attempt.get("firstBlocker"):
            source = f" [Collector receipt]({attempt['receipt']})" if attempt.get("receipt") else ""
            lines += ["", f"Job `{attempt['job']}` · {attempt['firstBlocker']}{source}"]
    return lines


def render(review, directory=Path(".")):
    """A reassessment's page. Its first lines say what it found wrong, and word its own question as the comparison
    it is (review_findings.py)."""
    import review_findings
    lines = ["# Proof Workflow review", "", review["summary"], ""]
    lines += review_findings.headline(review, anchors=False)  # this page has a table of claims, no section for each
    own = review_findings.own_question(review, review["claims"])
    lines += [f"**Primary outcome — {own or review['primaryOutcome']}.** {review['limitation']}", "",
              "| Subject | Consumer | Selected method |", "|---|---|---|"]
    for row in review["routing"]["rows"]:
        lines.append(f"| {row['subject']} | {row['consumer']} | {row['method']} |")
    if review.get("changedExecutableMethods",{}).get("basis") == "complete pinned source difference":
        lines += ["", "The complete source difference has zero executable method edits. [Pinned blobs](routing.json)"]
    import project_review
    if conditions := project_review.setup_conditions(review, directory):      # what the setup this assessment rests on turned off, edited or rebuilt
        lines += ["", *conditions[:-1]]
    lines += protocol_lines(review)
    if inspection := review.get("bytecodeInspection"):
        lines += ["", f"**{inspection['method'].capitalize()} — {inspection['status']}.** {inspection['statement']}",
                  "", inspection["domain"], "", f"Independent control — {inspection['control']['statement']}"]
        if inspection.get("firstOperation"):
            lines.append("")
            for side, stops in inspection["firstOperation"].items():
                lines.append(f"- {side} · " + ". ".join(stops.values()) + ".")
        links = f"[Registered question]({inspection['registration']})"
        if inspection.get("receipt"):
            label = "Target result" if inspection["method"].startswith("strict ") else "Class-file result"
            links += f" · [{label}]({inspection['receipt']})"
        if inspection.get("capture"):
            links += f" · [First JVM capture]({inspection['capture']})"
        if inspection.get("targetReceipt"):
            links += f" · [Strict target and original controls]({inspection['targetReceipt']})"
        if inspection.get("priorReceipt"):
            links += f" · [Original cold-start stop]({inspection['priorReceipt']})"
        lines += ["", links]
        if "targetResults" in inspection:
            lines += ["", "| Cold application startup | Original target | Current strict result | JVM control inputs |",
                      "|---|---|---|---:|"]
            for side, outcome in inspection["targetResults"].items():
                lines.append(f"| {side} | [Earlier receipt]({inspection['priorReceipts'][side]}) | "
                             f"[{outcome['status']}]({outcome['receipt']}) | {outcome['observations']} |")
            controls = f"[Image, original JVM and checker controls]({inspection['controlsReceipt']})"
            if inspection.get("lookupReceipt"):
                controls += f" · [Original lookup inside Guava]({inspection['lookupReceipt']})"
            lines += ["", controls]
        for attempt in inspection.get("attempts", []):
            if attempt.get("firstBlocker"):
                lines += ["", f"Job `{attempt['job']}` · {attempt['firstBlocker']}"]
    for caller in review.get("linkedCallers", []):
        lines.extend(["", caller["scope"], "", "| Linked question | Scope | Original JVM verdict |",
                      "|---|---|---|"])
        for q in caller["questions"]:
            scope = ", ".join(q["parentQuestions"]) or "independent control"
            label = f"[{q['verdict']}]({q['receipt']})" if q["receipt"] else q["verdict"]
            lines.append(f"| {q['id']} | {scope} | {label} |")
        for q in caller["questions"]:
            lines += ["", f"**{q['id']}** · {q['statement']}" if q["verdict"] == "established"
                      else f"**{q['id']} · registered prediction.** {q['statement']}", "", q["domain"]]
            if q["firstOperation"]:
                lines.append(f"First stop — {q['firstOperation']}.")
            lines += ["", q["limitation"]]
        lines += ["", f"[Registered predictions and controls]({caller['registration']}) · [Environment and inputs]({caller['request']})"]
        for attempt in caller["attempts"]:
            if attempt.get("firstBlocker"):
                lines += ["", f"Job `{attempt['job']}` · {attempt['firstBlocker']}."]
    if stop := review.get("firstPublicationStop"):
        lines += ["", f"An earlier delivery stopped here. {stop['reason']} [First stop]({stop['receipt']})"]
    if primary := next((q for q in review["claims"] if q["role"].lower()=="intent"),None):
        statement = primary["statement"]
        if primary["verdict"] != "established":
            statement = f"**Registered prediction ({primary['verdict']}).** {statement}"
        lines += ["", statement, ""]
        for side,r in primary["sides"].items():
            if "observed" in r:
                lines.append(f"- {side} · `{json.dumps(r['observed'],ensure_ascii=False)}`. [Original observation]({r['receipt']})")
    for row in review["routing"]["rows"]:
        if edits := row.get("changedDocumentation"):
            lines += ["","Changed contract","","```diff",*edits,"```"]
    for q in review["claims"]:
        if q["formal"]:
            for side,f in q["formal"].items():
                lines.append(f"- {q['id']} · {side} · strict {f['status']}. {f.get('firstOperation','')} [Bounded receipt]({f['receipt']})")
    lines += ["", "[Source routing](routing.json) · [Registration](plan.json) · "
              f"[Predecessor]({review['previousReport']})", "",
              "## Registered evidence", "", "| Population and question | Evidence | Paired verdict | Strict proof |",
              "|---|---|---|---|"]
    for q in review["claims"] + review["priorQuestions"]:
        label = q["verdict"]
        if q["pairedReceipt"]:
            label = f"[{label}]({q['pairedReceipt']})"
        strict = ", ".join(f"[{side} {f['status']}]({f['receipt']})" for side,f in q["formal"].items()) or "—"
        lines.append(f"| {q['population']} · {q['id']} | {q['evidenceClass']} | {label} | {strict} |")
    for q in review["claims"]:
        if prior := q.get("priorRoutingEvidence"):
            links = [f"[Earlier {s} receipt]({row['receipt']})" for s, row in prior["sides"].items() if row.get("receipt")]
            if prior["pairedReceipt"]:
                links.append(f"[Earlier paired receipt]({prior['pairedReceipt']})")
            lines += ["", f"**{q['id']} · open.** {q['firstOperation']} The earlier verdict was {prior['verdict']}. "
                      + " · ".join(["[Current routing](routing.json)", *links])]
    if review["attempts"]:
        lines += ["", "## Fresh measurements", ""]
        for q in review["claims"]:
            if obs := q.get("freshObservation"):
                lines.append(f"- {q['id']} · {obs['status']} on the two registered inputs. [Original JVM observations]({obs['receipt']})")
        if reached := review.get("implementationReach"):
            for side,samples in reached["sides"].items():
                methods = sorted({h["method"] for sample in samples for h in sample["entries"]})
                lines.append(f"- {side} · "+(", ".join(f"`{m}`" for m in methods) or "no selected entry witnessed")+
                             f". [Plain and instrumented executions]({reached['receipt']})")
        for attempt in review["attempts"]:
            if attempt.get("firstBlocker"):
                lines.append(f"- Job `{attempt['job']}` · {attempt['firstBlocker']}")
    lines += ["", f"This assessment reopened {len(review['priorAttempts'])} original job receipts. "
              f"The parent is `{review['revisions']['parent']}` and the landed revision is `{review['revisions']['fix']}`.", ""]
    if review.get("evidenceNotes"):
        lines += ["[Scope and remaining obligations](evidence-notes.md)", ""]
    return "\n".join(lines)


def paired_formal(claim, formal):
    if (claim.get("formalRelation") != "same-property" or claim.get("role", "").lower() == "control"
            or set(formal) != {"parent","fix"}):
        return False
    left, right = formal["parent"], formal["fix"]
    return (all(f.get("status") == "established" and f.get("receipt") for f in (left,right))
            and all(k in left and k in right and left[k] == right[k] for k in ("assert","assume","bounds","checkedEntry","jdk"))
            and bool(left["checkedEntry"]) and bool(left["assert"]) and bool(left["bounds"]) and bool(left["jdk"]))


def finite_return_verdicts(claim, control):
    """Check each side's registered return prediction against its receipt and unchanged control."""
    from targets import public_comparison
    if (claim["id"] == control["id"] or control["expected"]["parent"] != control["expected"]["fix"]
            or set(claim["sides"]) != {"parent", "fix"}):
        return {}
    verdicts = {}
    for side, row in claim["sides"].items():
        expected = claim["expected"][side]
        observed = row.get("observation")
        if (not isinstance(expected, dict) or set(expected) not in ({"return"}, {"contains"})
                or not isinstance(observed, dict) or set(observed) != {"return"}
                or row["kind"] != "finite original JVM" or not row.get("receipt")):
            return {}
        if "contains" in expected and (not isinstance(observed["return"], str)
                or not isinstance(expected["contains"], list) or not expected["contains"]
                or not all(isinstance(part, str) and part for part in expected["contains"])):
            return {}
        agrees = public_comparison.agrees(expected, observed)
        if row["conclusion"] != ("matched" if agrees else "unexpected difference"):
            return {}
        verdicts[side] = "established" if agrees else "refuted"
    return verdicts


def live_summary(review, routing):
    def matched_on_both(claim):
        return (set(claim["sides"]) == {"parent", "fix"} and set(claim.get("expected") or {}) == {"parent", "fix"}
                and all(row["kind"] == "finite original JVM" and row["conclusion"] == "matched" and row.get("receipt")
                        for row in claim["sides"].values()))

    subjects = {r["id"]:r["subject"] for r in routing["rows"]}
    questions = []
    by_id = {c["id"]:c for c in review["claims"]}
    for claim in review["claims"]:
        subject = subjects.get(claim.get("subjectId"), "unknown")
        record = question_result(claim, subject, Path.cwd(), Path.cwd())
        record["population"] = "new"
        control = by_id.get(claim.get("control"))
        expected = claim.get("expected") or {}
        if (record["verdict"] == "open" and set(expected) == {"parent","fix"} and control
                and control["role"].lower() in ("control", "preservation") and claim.get("falsifier") and claim.get("domain")
                and (claim["id"] != control["id"] or claim["role"].lower() == "control") and matched_on_both(control)):
            if matched_on_both(claim):
                record["verdict"] = "established"
            else:
                verdicts = finite_return_verdicts(claim, control)
                if "refuted" in verdicts.values():
                    for side, verdict in verdicts.items():
                        record["sides"][side]["finiteVerdict"] = verdict
                    record["verdict"] = "refuted"
        questions.append(record)
    outcome = primary_outcome(questions, covered="covered")
    counts = Counter(q["evidenceClass"] for q in questions)
    proofs = sum(1 for q in questions if q["subject"] == "shipped-runtime" and q["pairedFormal"])
    return {"routing":routing,"qualifiedQuestions":questions,"primaryOutcome":outcome,
            "evidenceClasses":dict(counts),"pairedProductProofs":proofs}


def inspection_subject(directory, routing, review, check, bindings):
    """Recover the inspected artifact from the registration sealed by its own receipt."""
    try:
        raw = within(directory, check["registration"]).read_bytes()
        if check.get("receipt"):
            sealed = within(directory, check["receipt"]).read_bytes()
            if digest(sealed) != check.get("sha256") or json.loads(sealed).get("registrationSha256") != digest(raw):
                return None
        request = json.loads(raw)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    if (not isinstance(request, dict) or request.get("routingSha256") != project_routing.digest(routing)
            or any(request.get(k) != review.get(k) for k in ("revisions", "assessment", "url"))
            or any(request.get(k) != check[k] for k in ("id", "parentQuestions"))):
        return None
    if request.get("subjectId"):
        return request["subjectId"]
    # Earlier inspections named only their parent obligations.
    parents = {bindings.get(ident) for ident in check["parentQuestions"]}
    return next(iter(parents)) if len(parents) == 1 else None


def subject_evidence(directory, routing, review):
    """Index the published questions by their registered subject, keeping same-kind modules distinct."""
    subjects = {r["id"]: {"id": r["id"], "subject": r["subject"], "decision": r["decision"],
                          "paths": list(dict.fromkeys(f["path"] for f in r["files"])), "evidence": []}
                for r in routing["rows"]}
    index = {"subjects": list(subjects.values()), "unattributed": []}
    plan_file = directory / "plan.json"
    if (not plan_file.is_file() or review.get("planSha256") != digest(plan_file.read_bytes())
            or review.get("routing") != routing):
        return {**index, "binding": "unknown", "reason": "No published review binds this plan and source decision."}
    plan = load(plan_file)
    bindings = {q["id"]: q.get("subjectId") for q in plan["claims"]}
    index["binding"] = "registered plan"
    if plan.get("route", {}).get("kind") == "pinned-source" and review.get("state") == "reported":
        index["sourceDisposition"] = "handoff.json"

    def add(subject, evidence):
        rows = subjects[subject]["evidence"] if subject in subjects else index["unattributed"]
        rows.append(evidence)

    questions = review["claims"] if review.get("reuse") else review.get("qualifiedQuestions", [])
    for q in questions:
        subject = bindings.get(q["id"])
        if subject is not None and q.get("subject") != subjects.get(subject, {}).get("subject"):
            subject = None
        refs = [q.get("freshObservation", {}).get("receipt"), q.get("pairedReceipt")]
        refs.extend(s.get("receipt") or s.get("admissionReceipt") for s in q["sides"].values())
        refs.extend(f.get("receipt") for f in q["formal"].values())
        conditional = {}
        if q.get("conditionalScope"):
            conditional = {k: q[k] for k in ("conditionalScope", "entryConditions", "publicEntry")}
            refs.append(q["publicEntry"]["receipt"])
            transfer = review.get("conditionalFrameTransfer", {})
            if (subject in subjects and transfer.get("status") == q["verdict"] == "established"
                    and transfer.get("publicEntry") == q["publicEntry"]
                    and transfer.get("receipt") and transfer["receipt"] == q["sides"].get("fix", {}).get("receipt")):
                if transfer.get("byClaim"):
                    from project_frame_transfer import PUBLIC_RELEASE_PROFILE
                    if transfer.get("profile") == PUBLIC_RELEASE_PROFILE:
                        from project_exchange_entry import coverage_for_question
                    else:
                        from project_callback_entry import coverage_for_question
                    counts = coverage_for_question(transfer, q)
                elif transfer.get("claim") == q["id"] and transfer.get("scope") == q["conditionalScope"]:
                    counts = transfer.get("coverage")
                else:
                    counts = None
                if counts is not None:
                    conditional["coverage"] = counts
                    conditional.update({k: transfer[k] for k in ("firstOutside", "wholeCaller", "javaScheduleDenominator",
                                        "remainingPremises") if k in transfer})
                    refs.extend(transfer.get(k) for k in ("bindings", "returnTypeEvidence", "returnClasses", "prefixGraph"))
        histories = review.get("permissionHistories", {})
        history = histories.get("claims", {}).get(q["id"])
        if (subject in subjects and history and history["status"] == q["verdict"]
                and history["receipt"] == q["sides"].get("fix", {}).get("receipt")
                and history["domain"] == q["domain"] and history["control"] == q.get("control")):
            conditional.update(implementationSides=["fix"], domain=history["domain"], control=history["control"],
                               wholeCaller=histories["wholeCaller"], assumptions=histories["assumptions"])
            if history["status"] == "established":
                conditional.update(coverage=history["coverage"], graphSha256=history["graphSha256"])
                refs.append(history["localFrames"])
                if history.get("independentCover"):
                    refs.append(history["independentCover"])
            else:
                conditional.update(firstOperation=history["firstOperation"], diagnostic=history["diagnostic"])
            refs.extend([history["observer"], histories["wholeCaller"]["receipt"]])
        add(subject, {"kind": "registered question", "id": q["id"], "role": q["role"],
                      "method": q["evidenceClass"], "verdict": q["verdict"],
                      "sides": {side: data["outcome"] for side, data in q["sides"].items()},
                      "strict": {side: data["status"] for side, data in q["formal"].items()},
                      "receipts": list(dict.fromkeys(r for r in refs if r)), **conditional})
    published = {q["id"] for q in questions}
    for q in plan["claims"]:
        if q["id"] not in published:
            add(q.get("subjectId"), {"kind": "registered question", "id": q["id"], "role": q.get("role", "unknown"),
                                     "method": q.get("method", "unknown"), "verdict": "unknown", "receipts": []})
    for group in review.get("linkedCallers", []):
        for q in group["questions"]:
            add(q["subjectId"], {"kind": "linked caller", "id": q["id"], "role": q["role"], "method": q["evidenceClass"],
                                 "verdict": q["verdict"], "registration": group["registration"],
                                 "receipts": [q["receipt"]] if q["receipt"] else []})
    if check := review.get("bytecodeInspection"):
        subject = inspection_subject(directory, routing, review, check, bindings)
        add(subject, {"kind": "inspection", "id": check["id"], "method": check["method"], "verdict": check["status"],
                      "sides": check["sides"], "registration": check["registration"],
                      "receipts": [check["receipt"]] if check.get("receipt") else []})
    if model := review.get("protocolModel"):
        registration = within(directory, model["registration"])
        bound = registration.is_file() and digest(registration.read_bytes()) == model.get("registrationSha256")
        add(model["subjectId"] if bound else None, {"kind": "protocol model", "id": model["id"], "method": model["method"],
                                                    "verdict": model["status"], "implementationSides": [], "registration": model["registration"],
                                                    "receipts": [model["receipt"]] if model.get("receipt") else []})
    return index


def rollup(root, members):
    """One disposition per submission position, and one qualified question per pair, generation and domain."""
    positions, questions, previous, jobs = [], {}, {}, {}
    inspections, inspection_jobs = {}, {}
    linked, linked_jobs = {}, {}
    protocols, protocol_jobs = {}, {}
    selected_generations = {}
    for index, member in enumerate(members, 1):
        if member["position"] != index:
            raise project_pr.Problem("the input position list is incomplete or out of order")
        case = within(root, member["case"])
        pair = load(case/"comparison.json")
        if case != root/project_pr.folder(pair) or pair["url"] != member["url"]:
            raise project_pr.Problem("the input position belongs to a different comparison")
        decision = project_routing.checked(case, pair)
        report = load(case/"review.json") if (case/"review.json").exists() else {}
        positions.append({"position":index,"url":pair["url"],"case":member["case"],"assessment":pair.get("assessment"),
                          "route":decision["decision"] if decision else "unknown",
                          "primary":report.get("primaryOutcome","unknown"),"state":report.get("state","submitted"),
                          "subjects":[r["subject"] for r in (decision or {}).get("rows",[])]})
        if decision:
            positions[-1]["subjectEvidence"] = subject_evidence(case, decision, report)
            if unknown := [r for r in decision["rows"] if r["decision"] == "open"]:
                positions[-1]["unresolvedSubjects"] = [{"id": r["id"], "firstOperation": r["rationale"][0]} for r in unknown]
        else:
            positions[-1]["subjectEvidence"] = {"binding": "unknown", "reason": "No pinned subject inventory.",
                                                "subjects": [], "unattributed": []}
        for attempt in report.get("priorAttempts", []):
            previous[attempt["job"]] = attempt.get("status","unknown")
        for attempt in report.get("attempts", []):
            jobs[attempt["job"]] = attempt.get("status",attempt.get("state","unknown"))
        order = (pair.get("submittedAt",""), member["case"])
        if model := report.get("protocolModel"):
            key = (pair["url"], pair["before"], pair["after"], model["id"], model["domain"])
            if key not in protocols or order >= protocols[key][0]:
                protocols[key] = (order, {"case": member["case"], **model})
            for attempt in model["attempts"]:
                protocol_jobs[attempt["job"]] = attempt
        for caller in report.get("linkedCallers", []):
            for attempt in caller["attempts"]:
                linked_jobs[attempt["job"]] = attempt
            for q in caller["questions"]:
                key = (pair["url"], pair["before"], pair["after"], q["id"], q["domain"], project_routing.digest(q["expected"]))
                if key not in linked or order >= linked[key][0]:
                    linked[key] = (order, {"case": member["case"], "registration": caller["registration"], **q})
        if inspection := report.get("bytecodeInspection"):
            key = (pair["url"], pair["before"], pair["after"], inspection["id"], inspection["domain"], tuple(inspection["sides"]))
            if key not in inspections or order >= inspections[key][0]:
                inspections[key] = (order, {"case": member["case"], **inspection})
            for attempt in inspection["attempts"]:
                inspection_jobs[attempt["job"]] = attempt.get("status", attempt.get("state", "unknown"))
        data = report.get("claims",[]) + report.get("priorQuestions",[]) if report.get("reuse") else report.get("qualifiedQuestions",[])
        for q in data:
            key = (pair["url"],pair["before"],pair["after"],q["id"],q["domain"],
                   project_routing.digest(q.get("expected")))
            if key not in selected_generations or order >= selected_generations[key]:
                selected_generations[key] = order
                questions[key] = {"case":member["case"],**q}
    populations = {}
    by_method, by_subject, relations = Counter(), Counter(), Counter()
    formal = Counter()
    for q in questions.values():
        group = populations.setdefault(q["population"],Counter())
        group[q["verdict"]] += 1
        if q["population"] == "original":
            by_method[q["evidenceClass"]] += 1
            by_subject[q["subject"]] += 1
            relations[q.get("expectedRelation","unknown")] += 1
        if q["subject"] != "shipped-runtime" or q["role"].lower() == "control":
            continue
        for side, f in q["formal"].items():
            if f["status"] == "established":
                formal[side] += 1
        if q["pairedFormal"]:
            formal["paired"] += 1
    linked_summary = {}
    if linked:
        rows = [q for _, q in linked.values()]
        linked_summary = {"linkedCallerQuestions": rows, "linkedCallerAttempts": list(linked_jobs.values()),
                          "linkedCallerVerdicts": {role: dict(Counter(q["verdict"] for q in rows if q["role"] == role))
                                                   for role in ("Narrower obligation", "Control")}}
    conditional = [check for _, check in inspections.values() if check["method"] == "strict bytecode after observed initialization"]
    if conditional:
        counts = Counter(side for check in conditional if check["status"] == "established" and check.get("targetReceipt")
                         and check.get("capture") and check.get("subject") == "shipped-runtime" for side in check["sides"])
        linked_summary["strictProductProofsAfterObservedStartup"] = {s: counts[s] for s in ("parent", "fix", "paired")}
    if protocols:
        rows = [model for _, model in protocols.values()]
        linked_summary.update(protocolModels=rows, protocolModelVerdicts=dict(Counter(m["status"] for m in rows)),
                              protocolModelJobs=list(protocol_jobs.values()))
    nonruntime = {"documentation", "ci-build", "repository-test", "published-test-tooling"}
    scoped_out = sum(row["route"] in ("scope", "focused") and bool(row["subjects"]) and set(row["subjects"]) <= nonruntime
                     for row in positions)
    return {"schema":"project-routing-rollup/v1", **linked_summary, "received":len(members),"positions":positions,
            "classified":sum(row["route"] not in ("unknown","open") and not row.get("unresolvedSubjects") for row in positions),
            "scopedOutOfRuntimeProof":scoped_out,
            "unresolvedOrBlocked":sum(row["route"] in ("unknown","open") or row["state"] == "blocked" or
                                      bool(row.get("unresolvedSubjects")) for row in positions),
            "primaryOutcomes":dict(Counter(row["primary"] for row in positions)),
            "originalQuestionEvidence":dict(by_method),"originalQuestionSubjects":dict(by_subject),
            "originalExpectedRelations":dict(relations),"questions":list(questions.values()),
            "populations":{k:dict(v) for k,v in populations.items()},"strictProductProofs":{
            k:formal[k] for k in ("parent","fix","paired")},"priorJobs":dict(Counter(previous.values())),
            "assessmentJobs":dict(Counter(jobs.values())), "additionalInspections":[item for _, item in inspections.values()],
            "inspectionJobs":dict(Counter(inspection_jobs.values()))}
