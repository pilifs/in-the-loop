"""Prepare immutable, reviewable proposals and replay them against the writer's pinned inputs.

A preview never reserves a writer command. Each member carries its own prior version.
Reapplying a recorded request has no effect. A declined report is a separate human act.
"""
from __future__ import annotations

import subprocess
from datetime import datetime, timezone

import finding_confirmation as fc
import finding_reports as reports
import held_results
import review_candidates as candidates


SCHEMA = "finding-proposal/v1"


def verified_source(repo, src):
    """Bind an ad hoc legacy source to a real Git object as well as its pinned path."""
    result = subprocess.run(["git", "-C", str(repo), "--no-replace-objects", "cat-file", "blob",
                             src["revision"] + ":" + src["path"]], capture_output=True)
    if result.returncode:
        raise ValueError("source absent at supplied Git revision")
    return result.stdout


def latest(old):
    return (old.get("assessments") or [{}])[-1]


def prepare(root, proposals, *, actor=None, timestamp=None, rows=None, repo=None, decisions=None):
    """The request for PROPOSALS and the decisions after it. DECISIONS: those before it, if the caller has read them."""
    if rows is None:
        rows = {r["id"]: r for r in candidates.joined(root)["candidates"]}
    decisions = candidates.decisions(root) if decisions is None else decisions
    cache = {}
    edits = []
    for proposal in proposals:
        reports.require("attack" in proposal, held_results.ASK)
        reports.validate(proposal)
        ident = fc.identity(proposal)
        old = decisions.get(ident, {})
        if (old.get("choices") and (old["choices"][-1]["choice"] != "pending" or any(
                c.get("issue") for c in old["choices"])) and proposal["action"] in reports.DRAFTS):
            raise ValueError("filing choice already made")
        binding = fc.inputs_for(root, rows.get(ident), proposal, cache=cache)
        if "source" in proposal and verified_source(repo or root, proposal["source"]) != (root / proposal["source"]["path"]).read_bytes():
            raise ValueError("source has changed since the selected revision")
        safe = {k: v for k, v in proposal.items() if k != "report"}
        edits.append({"subject": ident, "previous": fc.digest(old), "proposal": safe, "binding": binding})
    request = {"schema": SCHEMA, "actor": actor or candidates.who(),
               "timestamp": timestamp or datetime.now(timezone.utc).isoformat(), "edits": edits}
    return request, apply(root, request, decisions, rows=rows, repo=repo)


def choose(root, ident, choice, why, issue=None):
    from decisions_store import person_at_terminal
    if not person_at_terminal():
        raise ValueError("filing decisions are made by a person at the terminal")
    current = candidates.decisions(root)
    old = current.get(ident, {})
    if not latest(old) or choice not in ("pending", "reported", "declined", "handled") or not isinstance(why, str) or not why.strip():
        raise ValueError("identify an assessment, a filing choice and a reason")
    if issue:
        reports.link(issue)
    if choice == "reported" and not issue:
        raise ValueError("a report needs its issue URL")
    members = latest(old)["proposal"].get("members", [ident])
    if any(key not in current or not latest(current[key]) for key in members):
        raise ValueError("inconsistent membership for " + ident)
    return {"schema": SCHEMA, "actor": "a person at their terminal", "timestamp": datetime.now(timezone.utc).isoformat(),
            "edits": [{"subject": key, "previous": fc.digest(current[key]),
                       "choice": {"choice": choice, "why": why, "issue": issue}} for key in members]}


def files(request):
    if not isinstance(request, dict) or not isinstance(request.get("edits"), list):
        return set()
    out = set()
    for edit in request["edits"]:
        binding = edit.get("binding") if isinstance(edit, dict) else None
        bound_files = binding.get("files") if isinstance(binding, dict) else None
        if isinstance(bound_files, dict):
            for path in bound_files:
                out.add(fc.checked_path(path))
    return out


def validate_groups(decisions, changed, *, choosing=()):
    for ident in changed:
        item = latest(decisions[ident])["proposal"]
        members = item.get("members", [ident])
        drafting = ident not in choosing and item["action"] in reports.DRAFTS
        if drafting and ident != item.get("primary", ident):
            raise ValueError("only the primary member can propose a draft")
        for member in members:
            other = latest(decisions.get(member, {})).get("proposal")
            if not other or (other.get("primary", member), sorted(other.get("members", [member]))) != (
                    item.get("primary", ident), sorted(members)):
                raise ValueError("inconsistent membership for " + member)
            if (other["public"], other.get("withdrawn", False)) != (item["public"], item.get("withdrawn", False)):
                raise ValueError("split withdrawn or private members out of a public group")
            if len(members) > 1 and other.get("groupReason") != item.get("groupReason"):
                raise ValueError("group requires one shared obligation, explanation and remedy")
            if drafting:
                choices = decisions[member].get("choices", [])
                if (other["issues"] or other["fixes"] or (choices and choices[-1]["choice"] != "pending")
                        or any(c.get("issue") for c in choices)):
                    raise ValueError("a group member already has a filing choice or an upstream match: " + member)


def apply(root, request, old, *, rows=None, repo=None, human=False):
    """Compute all updates in memory. The writer publishes the document and page together."""
    if (not isinstance(request, dict) or set(request) != {"schema", "actor", "timestamp", "edits"}
            or request["schema"] != SCHEMA or not request["edits"]
            or not reports.filled(request["actor"]) or not datetime.fromisoformat(request["timestamp"]).tzinfo):
        raise ValueError("expected a dated proposal from preview")
    if rows is None:
        rows = {r["id"]: r for r in candidates.joined(root)["candidates"]}
    new = dict(old)
    cache = {}
    subjects = {e["subject"] for e in request["edits"]}
    if len(subjects) != len(request["edits"]):
        raise ValueError("duplicate subject in proposal")
    choice_by_subject = {}
    for edit in request["edits"]:
        ident = edit["subject"]
        previous = old.get(ident, {})
        if edit["previous"] != fc.digest(previous):
            raise ValueError("conflicting assessment for " + ident + ", refresh its evidence before recording")
        base = {"actor": request["actor"], "at": request["timestamp"], "version": 1}
        if "choice" in edit:
            if not human or set(edit) != {"subject", "previous", "choice"} or not latest(previous):
                raise ValueError("filing decisions require a person")
            ch = edit["choice"]
            if (not isinstance(ch, dict) or set(ch) != {"choice", "why", "issue"}
                    or ch["choice"] not in ("pending", "reported", "declined", "handled")
                    or not isinstance(ch["why"], str) or not ch["why"].strip()):
                raise ValueError("identify an assessment, a filing choice and a reason")
            if ch["issue"] is not None:
                reports.link(ch["issue"])
            if ch["choice"] == "reported" and not ch["issue"]:
                raise ValueError("a report needs its issue URL")
            members = set(latest(previous)["proposal"].get("members", [ident]))
            if not members.issubset(subjects):
                raise ValueError("apply a filing choice to every member of the group")
            choice_by_subject[ident] = (members, ch)
            entry = {**base, **ch, "assessment": latest(previous)["revision"]}
            new[ident] = dict(previous, choices=[*previous.get("choices", []), entry])
            continue
        if set(edit) != {"subject", "previous", "proposal", "binding"}:
            raise ValueError("invalid amendment fields")
        proposal = edit["proposal"]
        reports.validate(proposal)
        if fc.identity(proposal) != ident or "report" in proposal:
            raise ValueError("invalid subject or private draft in the proposed decision")
        if "source" in proposal and verified_source(repo or root, proposal["source"]) != (
                root / proposal["source"]["path"]).read_bytes():
            raise ValueError("source bytes differ from pinned proof")
        binding = fc.inputs_for(root, rows.get(ident), proposal, cache=cache)
        if binding != edit["binding"]:
            raise ValueError("evidence changed for " + ident)
        prior = latest(previous)
        originally = prior.get("proposal", {})
        if proposal["date"] < originally.get("date", ""):
            raise ValueError("an earlier investigation cannot replace a later decision")
        if any(set(originally.get(k, [])) - set(proposal[k]) for k in ("issues", "fixes")):
            raise ValueError("retain matching upstream links across transitions")
        if proposal["action"] in reports.DRAFTS and (
                (previous.get("choices") or [{}])[-1].get("choice", "pending") != "pending"
                or any(c.get("issue") for c in previous.get("choices", []))):
            raise ValueError("an agent cannot overturn a filing decision")
        members = set(originally.get("members", [])) | set(proposal.get("members", []))
        if not members.issubset(subjects):
            raise ValueError("review every affected group member together")
        revision = dict(base, previous=prior.get("revision"), proposal=proposal, binding=binding,
                        evidenceSha256=fc.digest(binding))
        revision["revision"] = fc.digest(revision)
        new[ident] = dict(previous, assessments=[*previous.get("assessments", []), revision])
    for ident, (members, ch) in choice_by_subject.items():
        if any(choice_by_subject.get(m, (None, None))[1] != ch for m in members):
            raise ValueError("apply the same filing choice to every member of the group")
    validate_groups(new, subjects, choosing=choice_by_subject)
    return new


def verify_history(ident, history):
    prior = None
    for revision in history:
        if (revision.get("version") != 1 or revision["previous"] != prior or
                revision["revision"] != fc.digest({k:v for k,v in revision.items() if k != "revision"}) or
                fc.identity(revision["proposal"]) != ident or fc.digest(revision["binding"]) != revision["evidenceSha256"]):
            raise ValueError("invalid assessment history for " + ident)
        reports.validate(revision["proposal"])
        prior = revision["revision"]
