"""Private disclosure handoff for one qualified comparison, prior to any public projection.

The writer owns the frozen input and every rendered byte. A domain turn can answer
the disclosure question, but cannot supply the output list or an assessment of
another claim. Completion and filing decisions do not themselves answer it.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re

import finding_confirmation as fc
import finding_decisions
import finding_reports
import project_pr
import review_candidates
import review_findings
import review_preparation


SCHEMA = "finding-disclosure/v1"
QUESTION = ("Could releasing these materials, alone or with what's already public, "
            "materially expose users to harm?")
RENDERED = {"review.json", "review.md", "original-deployment.json", "subject-evidence.json", "runtime-setup.json"}


@dataclass
class Assessment:
    case: Path
    inputs: dict
    outputs: dict
    triggers: dict
    contributors: tuple
    answers: dict
    reason: str
    occurred_at: str | None = None

    def template(self):
        return {"schema": SCHEMA, "inputs": self.inputs["prepared"], "decision": "pending", "reason": "",
                "checks": dict.fromkeys(self.triggers, "pending")}

    def register(self, guard, pin):
        return guard.register("review/" + str(self.case), producer="writer_reviews", pin=pin,
                              inputs=self.inputs, outputs=self.outputs, contributors=list(self.contributors),
                              answers=self.answers, reason=self.reason, occurred_at=self.occurred_at)


def _outputs(root, case, manifest, snap):
    """Only the registration, renderer members and attested run outputs of this exact comparison."""
    pair = snap["pair"]
    if (snap.get("schema") != "project-review-input/v1" or manifest.get("schema") != "prepared-project-review/v1"
            or project_pr.folder(pair) != case or manifest.get("case", str(case)) != str(case)
            or snap["inputSha256"] != review_preparation.input_identity(snap)
            or any(manifest[k] != snap[k] for k in ("inputSha256", "assessment", "registration", "planRevision", "receipts"))
            or snap["plan"] != manifest["planSha256"] or not snap["registration"]):
        raise ValueError("unbound prepared review")
    wanted = {"comparison.json": snap["registration"], "plan.json": snap["plan"]}
    given = manifest["files"]
    if not {"review.json", "review.md"}.issubset(given):
        raise ValueError("incomplete prepared review")
    for name in RENDERED.intersection(given):
        wanted[name] = given[name]
    outputs = {}

    def take(name, digest):
        rel = fc.checked_path(str(case / name))
        p = root / rel
        if p.resolve() != root.resolve() / rel or not p.is_file():
            raise ValueError("unavailable prepared member")
        data = p.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("prepared member changed")
        outputs[rel] = data

    for name, digest in wanted.items():
        take(name, digest)
    plan = json.loads(outputs[str(case / "plan.json")])
    for job, receipt in snap["receipts"].items():
        for source, digest in receipt["outputs"].items():
            member = review_preparation.delivered_run_member(pair, plan, job, Path(source))
            if member and member.suffix in (".json", ".md", ".txt", ".csv", ".jsonl"):
                name = str(member.relative_to(case))
                if given.get(name) == digest:
                    take(name, digest)
    review = json.loads(outputs[str(case / "review.json")])
    if (review["url"] != pair["url"] or plan["url"] != pair["url"]
            or json.loads(outputs[str(case / "comparison.json")]) != pair
            or review.get("assessment") != pair.get("assessment") or review["revisions"] != plan["revisions"]
            or review["revisions"] != {"parent": pair["before"], "fix": pair["after"]}):
        raise ValueError("different comparison at disclosure")
    # A human-readable page can point to the job specification or an earlier
    # assessment. Keep that page separate if a link leaves this authorized set.
    page = str(case / "review.md")
    for link in re.findall(r"\]\(([^)\s]+)\)", outputs[page].decode()):
        if link.startswith(("#", "https://")):
            continue
        try:
            if fc.resolve_receipt(page, link.split("#", 1)[0]) in outputs:
                continue
        except ValueError:
            pass
        del outputs[page]
        break
    return outputs, review, plan


def _confirmation(root, case, claims, request, repo):
    """Revalidate the producer's actual proposal or an unchanged recorded assessment."""
    old = review_candidates.decisions(root)
    if request:
        # Retry after the exact preview has already been recorded.
        if not all((r := finding_decisions.latest(old.get(e["subject"], {}))) and
                   r["proposal"] == e.get("proposal") and r["binding"] == e.get("binding")
                   for e in request["edits"]):
            old = finding_decisions.apply(root, request, old, repo=repo)
    path = str(case / "review.json")
    valid = {}
    current = {row["id"]: row for row in review_candidates.candidates(root, folder=case) if row["review"] == path}
    for key, record in old.items():
        last = finding_decisions.latest(record)
        if not last:
            continue
        doc, binding = last["proposal"], last["binding"]
        row = current.get(key)
        if "source" in doc:
            if doc["source"]["path"] != path:
                continue
            claim_id = doc["source"]["claim"]
        elif row and binding.get("claimSha256") == fc.digest(claims.get(row["claim"])):
            claim_id = row["claim"]
        else:
            continue
        if claim_id not in claims or doc["review"] != "reviewed" or not doc["public"] or doc.get("withdrawn"):
            continue
        cache = {}
        current_binding = fc.inputs_for(root, row, doc, cache=cache)
        if fc.matches_recorded(root, row, current_binding, last, cache=cache):
            valid[claim_id] = (last["revision"], binding["files"])
    return valid


def _validate(answer, triggers):
    if (not isinstance(answer, dict) or set(answer) != {"schema", "inputs", "decision", "checks", "reason"}
            or answer["schema"] != SCHEMA or not finding_reports.filled(answer["reason"])
            or answer["decision"] not in ("clear", "pending", "doubt")
            or not isinstance(answer["checks"], dict) or set(answer["checks"]) != set(triggers)
            or any(value not in ("clear", "pending", "doubt", "fixture-checked") for value in answer["checks"].values())):
        raise ValueError("answer the disclosure question for these exact materials and all Refuted claims")


def assess(root, case, manifest, snapshot, answer=None, confirmation=None, *, repo=None):
    """Compute an independent disclosure result. A grade or RC list can never authorize bytes."""
    case = Path(case)
    outputs, review, plan = _outputs(root, case, manifest, snapshot)
    claims = {c["id"]: c for c in review.get("claims", [])}
    triggers = {i: fc.polarity(c) for i, c in claims.items() if fc.polarity(c) != "other"}
    # Reopening a prepared review after private installation also sees its own
    # outputs as inputs. Compare the underlying qualification and final bytes once.
    base = dict(snapshot, files={p: v for p, v in snapshot["files"].items() if p not in manifest["files"]})
    prepared = {"schema": SCHEMA, "case": str(case), "input": review_preparation.input_identity(base),
                "files": manifest["files"], "triggers": triggers}
    inputs = {"prepared": fc.digest(prepared), "qualification": snapshot["inputSha256"]}
    inputs.update({"receipt/" + job: r["receipt"] for job, r in snapshot["receipts"].items()})
    inputs.update({"file/" + name: sha for name, sha in snapshot["externalInputs"].items()})
    inputs.update({"file/" + str(case / name): sha for name, sha in base["files"].items()})
    if snapshot["batchSha256"]:
        inputs["file/" + snapshot["batchPath"]] = snapshot["batchSha256"]
    # The overall answer covers prose, both sides, questions, non-triggering claims and rich outputs.
    # Every refuted claim additionally needs a current confirmation for this assessment.
    expected = set(snapshot["selectedJobs"])
    expected.update(j["id"] for j in snapshot["view"]["jobs"]
                    if j.get("case") and j["case"] == snapshot["pair"].get("entry"))
    missing = expected - set(snapshot["receipts"])
    registered = {c["id"] for c in plan.get("claims", [])}
    owner = str(case)
    checks = {owner: "pending", owner + "#qualification": "pending"}
    candidates = {r["claim"]: r["id"] for r in review_findings.findings(review) if r.get("claim")}
    required = {i: owner + "#" + candidates.get(i, "claim/" + str(i)) for i in triggers}
    checks.update(dict.fromkeys(required.values(), "pending"))
    finished = [a["finishedAt"] for a in review.get("attempts", []) if a.get("finishedAt") and a.get("receiptSha256")
                and a["receiptSha256"] == snapshot["receipts"].get(a.get("job"), {}).get("receipt")]
    result = Assessment(case, inputs, outputs, triggers, tuple(sorted(checks)), checks,
                        "Waiting for the producing turn's safety answer",
                        max(finished, default=snapshot["pair"].get("submittedAt")))
    review_path = str(case / "review.json")
    private = False
    for record in review_candidates.decisions(root).values():
        for revision in record.get("assessments", []):
            bound = revision["binding"]
            if bound.get("review") != review_path and bound.get("source", {}).get("path") != review_path:
                continue
            if revision["proposal"].get("withdrawn"):
                checks[owner] = "withdrawn"
                result.reason = "The recorded assessment has been withdrawn"
                return result
            if revision == finding_decisions.latest(record) and not revision["proposal"]["public"]:
                private = True
    if confirmation is not None:
        if (not isinstance(confirmation, dict) or confirmation.get("schema") != finding_decisions.SCHEMA
                or not isinstance(confirmation.get("edits"), list) or not confirmation["edits"]
                or any(not isinstance(e, dict) or not isinstance(e.get("binding"), dict)
                       or not isinstance(e.get("proposal"), dict) for e in confirmation["edits"])):
            raise ValueError("expected a current confirmation preview")
        private |= any(not doc.get("public") for scope, doc in _scopes(confirmation) if scope == "review/" + owner)
    if private:
        result.reason = "Publication prohibited by the current assessment"
        return result
    if answer is not None:
        _validate(answer, triggers)
        if "doubt" in (answer["decision"], *answer["checks"].values()):
            checks[owner] = "doubt"
            result.reason = answer["reason"]
    if (review.get("state") != "reported" or missing or len(claims) != len(review.get("claims", []))
            or registered != set(claims) or any(c.get("control") and c["control"] not in claims for c in claims.values())):
        result.reason = "Waiting for qualified claims, controls and all expected receipts"
        return result
    for claim in claims.values():
        for side in (claim.get("sides") or {}).values():
            if isinstance(side, dict) and side.get("receipt"):
                resolved = fc.resolve_receipt(str(case / "review.json"), side["receipt"])
                if resolved not in outputs:
                    result.reason = "Waiting for the referenced evidence to be independently authorized"
                    return result
    checks[owner + "#qualification"] = "clear"
    if not answer:
        return result
    if answer["inputs"] != inputs["prepared"]:
        result.reason = "Qualified evidence or rendering changed. Reassess the final outputs"
        return result
    checks[owner] = answer["decision"] if checks[owner] != "doubt" else "doubt"
    result.reason = answer["reason"]
    if triggers:
        try:
            completed = _confirmation(root, case, claims, confirmation, repo or root)
        except (KeyError, ValueError, OSError, TypeError):
            result.reason = "Waiting for a valid confirmation against the final evidence"
            return result
        for claim, identity in required.items():
            control = review_findings.role(claims[claim]) == "control"
            decision = answer["checks"][claim]
            # A concern latches the unit above. Only an explicit fixture check closes a control.
            if claim in completed and decision in (("fixture-checked",) if control else ("clear", "doubt")):
                revision, dependencies = completed[claim]
                inputs["confirmation/" + claim] = revision
                inputs.update({"file/" + name: sha for name, sha in dependencies.items() if name not in outputs})
                checks[identity] = "doubt" if decision == "doubt" else "clear"
            elif checks[owner] != "doubt":
                result.reason = "Check the fixture first" if control else "Waiting for the current confirmation"
    return result


@lru_cache(maxsize=128)
def _verify_blobs(root, bindings):
    """Memoize only the verdict on immutable Git IDs. Recheck tree membership on every projection."""
    from git_objects import blobs, git_blob_id
    valid = True
    for oid, expected, data in blobs(root, bindings):
        if git_blob_id(data, len(oid)) != oid or hashlib.sha256(data).hexdigest() != expected:
            valid = False
    return valid


def current_files(authority, line, item):
    """Recheck every non-output dependency, including both layouts of the collector's receipt."""
    from promotion_records import layout
    from publication_guard.projection import entries
    names = {k.removeprefix("file/"): v for k, v in item["inputs"].items() if k.startswith("file/")}
    jobs = {k.removeprefix("receipt/"): v for k, v in item["inputs"].items() if k.startswith("receipt/")}
    paths = {job: {layout.result_rel(job, shape) + "/result.json" for shape in ("flat", "shards")} for job in jobs}
    found = entries(authority, line, sorted(set(names).union(*paths.values())))
    for job, candidates in paths.items():
        if not (present := candidates.intersection(found)):
            return False
        names.update(dict.fromkeys(present, jobs[job]))
    if set(found) != set(names):
        return False
    bindings = {(meta.split()[2].decode(), names[path]) for path, meta in found.items()}
    return not bindings or _verify_blobs(authority.root, tuple(sorted(bindings)))


def record(guard, assessment, answer, confirmation):
    """Save the producing turn's answer privately. It can arrive before the final review."""
    _validate(answer, assessment.triggers)
    actor = review_candidates.who()
    if (not actor.startswith(("Codex thread ", "Claude Code session ", "Agy conversation "))
            or confirmation and confirmation.get("actor") != actor):
        raise ValueError("submit the safety answer in the same identified producing turn as the preview")
    if answer["inputs"] != assessment.inputs["prepared"]:
        raise ValueError("the prepared disclosure inputs changed")
    if confirmation and any("report" in e.get("proposal", {}) for e in confirmation["edits"]):
        raise ValueError("a private draft is not a confirmation request")
    facts = {"actor": actor, "answer": answer, "confirmation": confirmation}
    scope = "review/" + str(assessment.case)
    if "doubt" in (answer["decision"], *answer["checks"].values()):
        guard.concern(scope, answer["reason"], cause=fc.digest(facts))
    elif confirmation and any(not d.get("public") for s, d in _scopes(confirmation) if s == scope):
        guard.concern(scope, "Publication prohibited by the proposed assessment", cause=fc.digest(facts))
    repo = guard.authority.baseline()["repository"]
    with guard.authority.ledger() as ledger, ledger.transaction():
        event = ledger.fact(repo, "DisclosureAnswered", scope,
                            fc.digest(facts), facts, ["disclosure"])
    return {"recorded": event["id"], "state": "private"}


def _scopes(request):
    for edit in request["edits"]:
        binding = edit.get("binding", {})
        path = binding.get("review") or binding.get("source", {}).get("path", "")
        if path.startswith("verification/projects/") and path.endswith("/review.json"):
            yield "review/" + str(Path(path).parent), edit["proposal"]


def fence_prohibitions(authority, request, cause):
    """Invalidate old authority before the writer records a validated private decision."""
    from decisions_store import person_at_terminal
    from publication_guard import current
    guard = current(authority.root)
    if not guard:
        return
    if any(e.get("proposal", {}).get("withdrawn") for e in request["edits"]) and not person_at_terminal():
        raise ValueError("withdrawing a protected assessment requires a person at the terminal")
    for scope, doc in _scopes(request):
        if doc.get("withdrawn"):
            guard.concern(scope, "Finding assessment withdrawn", withdrawn=True, cause=cause)
        elif not doc["public"]:
            guard.concern(scope, "Publication prohibited by the current assessment", cause=cause)


def reconsider(ledger, event, cmd):
    """Late or changed confirmations use the same durable delivery as late evidence."""
    for scope, _ in _scopes(cmd["payload"]["confirmation"]):
        if ledger.selected(scope)["command"]:
            ledger.fact(event["repository"], "DisclosureReconsider", scope, cmd["id"], {}, ["disclosure"])


def _supporting_files(root, case, request, pinned):
    """Load supplemental evidence from the current line without replacing any prepared bytes."""
    extra = finding_decisions.files(request)
    review_path = str(case / "review.json")
    for record in review_candidates.decisions(root).values():
        binding = finding_decisions.latest(record).get("binding", {})
        if binding.get("review") == review_path or binding.get("source", {}).get("path") == review_path:
            extra.update(binding.get("files", {}))
    return extra - {str(p) for p in pinned}


def deliver(authority, event):
    """Reopen the writer's accepted private manifest. Never trust a producer's file list or checkout."""
    from factory.landing.commit_writer import LINE, WriterError, key
    from publication_guard import current
    from factory.landing import writer_outputs
    from factory.base.places import scratch

    guard = current(authority.root)
    if not guard:
        raise WriterError("protected disclosure delivery cannot run without the guard")
    scope = event["aggregate"]
    with authority.ledger() as ledger:
        cmd = ledger.command(ledger.selected(scope)["command"])
        if not cmd or cmd["state"] != "completed":
            # The accepted review records a fresh delivery. Do not occupy a lease or wait for its jobs.
            return {"state": "awaiting-qualification"}
        answers = [json.loads(row[0]) for row in ledger.db.execute(
            "SELECT payload FROM events WHERE kind='DisclosureAnswered' "
            "AND json_extract(payload,'$.aggregate')=? ORDER BY seq", (scope,))]
    receipt = authority.receipt("review/" + cmd["id"])
    archive = authority.directory / "prepared-reviews" / cmd["payload"]["input"]
    snap = json.loads((archive / "input/input.json").read_bytes())
    identity = receipt["evidence"]["preparedManifest"]
    manifest = json.loads((archive / ("manifest-" + identity + ".json")).read_bytes())
    case = Path(manifest["case"])
    if (cmd["kind"] != "PrepareReview" or manifest["handler"] != cmd["payload"]["handler"]
            or scope != "review/" + str(case) or key(manifest) != identity or snap["inputSha256"] != cmd["payload"]["digest"]
            or receipt["after"] != cmd["answer"]["revision"]):
        raise WriterError("private review receipt does not match its qualification")
    tip = authority.ref(LINE)
    with scratch("disclosure-") as tmp:
        root = Path(tmp)
        wanted = [case / n for n in ("comparison.json", "plan.json", *manifest["files"])]
        writer_outputs.materialize(authority, receipt["after"], wanted, root)
        writer_outputs.materialize(authority, tip, [fc.DECISIONS], root)
        decision = assess(root, case, manifest, snap)
        matching = [a for a in answers if a["answer"]["inputs"] == decision.inputs["prepared"]]
        if matching:
            final = matching[-1]
            request = final["confirmation"]
            extra = _supporting_files(root, case, request, wanted)
            writer_outputs.materialize(authority, tip, extra, root)
            decision = assess(root, case, manifest, snap, final["answer"], request, repo=authority.root)
            # Inspect all answers even if two were queued before the first delivery.
            for previous in matching[:-1]:
                answer = previous["answer"]
                if "doubt" in (answer["decision"], *answer["checks"].values()) and "withdrawn" not in decision.answers.values():
                    decision.answers[str(case)] = "conflict"
                    decision.reason = previous["answer"]["reason"]
                    break
        with authority.ledger() as ledger:
            if ledger.selected(scope)["command"] != cmd["id"] or authority.ref(LINE) != tip:
                raise WriterError("stale disclosure assessment")
        unit = decision.register(guard, receipt["after"])
    return {"state": "assessed", "unit": unit}
