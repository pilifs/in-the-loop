"""Compare supplied observations with the two-pair pilot inventory. No command or permission is issued.

Run python3 -m factory.campaign_pilot PACKET --at UNIX_SECONDS. See campaign-pilot/README.md.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re

from factory.base import layout
from factory.base.problem import Problem
from factory.base.refs import full_sha, key
from factory.rules import campaign_admission as writer, campaign_dispatch as dispatch, campaign_integration
from factory.rules import campaign_queue, campaigns, planning_selection
from factory.services import selection_sources

ROOT = Path(__file__).resolve().parents[3]
PACKAGE = ROOT / "build/orchestration/campaigns/campaign-pilot"
SOURCE = PACKAGE / "pilot-evidence-v1.json"
EARLIER = "factory/campaign_evidence/records/the-return" + ".json"    # the name that the manifest has for the earlier recording
ERRORS = (KeyError, TypeError, ValueError, Problem, OSError, AttributeError)


def require(test, reason):
    if not test:
        raise ValueError(reason)


def digest(value, label):
    require(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) and len(set(value)) > 1,
            f"missing or placeholder {label}")
    return value


def revision(value, label):
    require(value and len(set(full_sha(value))) > 1, "missing or placeholder " + label)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON field")
    return obj


def decode(data, expected=None):
    if expected is not None:
        require(hashlib.sha256(data).hexdigest() == digest(expected, "source digest"), "source bytes changed")
    row = json.loads(data, object_pairs_hook=unique)
    require(type(row) is dict, "expected a document")
    return row


def document(path, expected=None):
    require(not path.is_symlink() and path.is_file(), "missing or redirected input")
    return decode(path.read_bytes(), expected)


def inventory(manifest):
    """Only package-owned paths are relative to the checkout. Earlier results never satisfy a requirement."""
    for name, component in manifest["components"].items():
        try:
            files = {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in component["files"]}
            require(key(files) == component["build"], "source build changed")
            if prior := component.get("background"):
                require(hashlib.sha256((ROOT / prior["file"]).read_bytes()).hexdigest() == prior["sha256"],
                        "earlier report changed")
        except ERRORS as error:
            yield f"{name} · {error}. Pin the component and repeat its checks."


def resolve(manifest, subject, at):
    """Compare the projections supplied by the owners. Only Q119 and Q120 can verify their own signed inputs."""
    proposal, ref, grant = subject["proposal"], subject["selection"], subject["permission"]
    teams = campaigns.validate(proposal)
    require(len(teams) == 2, "exactly two pairs required")
    revision(proposal["base"], "base")
    for member in proposal["members"]:
        for field in ("folder", "assignment"):
            digest(member[field], field)
    for field in ("manager", "frozen"):
        digest(proposal[field], field)
    for field in ("membership", "readiness", "run", "bundle", "producer", "backup", "journal"):
        digest(subject[field], field)
    for field in ("receipt", "binding"):
        digest(ref[field], "selection " + field)
    require(set(ref) == set(planning_selection.FIELDS) and ref["scope"] == "campaign" and
            ref["id"] == "campaign/" + proposal["campaign"] and ref["coverage"] == {"whole": proposal["parent"]}
            and ref["queues"] == [proposal["parent"]], "Q119 · expected the exact selected campaign parent")
    require(type(ref["edition"]) is int and ref["edition"] == proposal["edition"] and ref["sha256"] == proposal["frozen"],
            "Q119 · wrong edition or selected bytes")
    for n in (ref["generation"], subject["tenure"], grant["sequence"]):
        require(type(n) is int and n > 0, "invalid selection, manager, permission or stop generation")
    require(type(subject["stopGeneration"]) is int and subject["stopGeneration"] >= 0, "unknown stop generation")
    require(re.fullmatch(selection_sources.NAME, subject["contact"]) and re.fullmatch(selection_sources.ID, ref["id"]),
            "Q119 · invalid manager contact or parent name")
    needed = {campaign_queue.task_id(proposal["campaign"], part): key(["check", check])
              for part, check in manifest["tasks"].items()}
    require(subject["required"] == needed, "Q110 · required outcome map changed")
    require(subject["assignments"].keys() == needed.keys() and sorted(subject["assignments"].values()) == teams,
            "one original assignment per pair required")
    for name in ("privateHead", "changedBase"):
        revision(subject.get(name), name)
    require(len({proposal["base"], subject["changedBase"], subject["privateHead"]}) == 3, "base change or private head missing")
    people = [proposal["manager"], *(m["owner"] for m in proposal["members"])]
    require(len(subject["ordinaryPair"]) == 2 and len(set(people + subject["ordinaryPair"])) == 7,
            "parallel ordinary delivery requires a separate pair")
    for who in people + subject["ordinaryPair"]:
        digest(who, "participant")
    require(set(subject["software"]) == {"operator", "sender", "itl", *people, *subject["ordinaryPair"]},
            "supply all operator, runtime and client builds")
    for version in subject["software"].values():
        digest(version, "software build")
    limits = grant["limits"]
    require(limits.keys() == dispatch.MAXIMUM.keys() and
            all(type(limits[k]) is int and 0 <= limits[k] <= cap for k, cap in dispatch.MAXIMUM.items()),
            "missing or excessive campaign limits")
    require(key(grant["limits"]) == key(manifest["limits"]), "permission limits differ from the pilot")
    digest(grant["receipt"], "grant receipt")
    require(all(type(n) is int for n in (grant["start"], grant["until"], subject["stopAt"])) and
            0 < grant["until"] - grant["start"] <= dispatch.DAY, "invalid grant window")
    end = min(grant["until"], subject["stopAt"])
    require(grant["start"] <= at, "Q108 · grant not yet active")
    require(at < grant["until"], f"Q108 · grant expired at {grant['until']}")
    require(at < subject["stopAt"], f"Q150 · exercise stopped at {end}")
    return end


def reversal(sent, reply, by_submission, by_parent, *, on_line, withdrawn=False):
    """Explain a stand-in writer observation using CAM-06. Never submit, withdraw, close or release here."""
    require(writer.attempt(sent) == sent and re.fullmatch("commit/[0-9a-f]{64}", sent["submission"]) and type(withdrawn) is bool,
            "reconcile the original writer attempt")
    digest(sent["submission"][7:], "submission")
    digest(sent["freeze"], "freeze")
    revision(sent["revision"], "return revision")
    revision(sent["expectedBase"], "return base")
    require(reply in (None, "never-sent", "unknown", "refused", "accepted"), "unknown reply")
    require(by_submission == by_parent, "reconcile the two writer receipt names")
    if by_parent is not None:
        errors = by_parent["evidence"]["integrity"]["errors"]
        require(on_line is True and by_parent["state"] == "accepted" and type(errors) is int and errors == 0
                and by_parent["after"] == sent["revision"] and writer.answered(sent, by_parent),
                "reconcile the exact submission, freeze, candidate, base and writer ancestry")
    elif on_line is not False:
        raise ValueError("uncertain writer position, reconcile before reversal")
    if reply is None and by_parent is None and not withdrawn:
        return "pause before submission, confirm withdrawal under the writer locks"
    result = writer.disposition(reply, by_parent is not None, current=True, withdrawn=withdrawn)
    if result == "unknown":
        return "pause and reconcile the original attempt, keep the reservations and private head"
    if result == "accepted":
        return "preserve the accepted history, close against the receipt, reverse only by an ordinary reviewed change"
    return "abandon the settled return, keep history and settle outstanding work before explicit release"


def combined(facts, subject):
    sent = facts["sent"]
    answer = reversal(sent, facts["reply"], facts["bySubmission"], facts["byParent"], on_line=facts["onLine"])
    require(facts["byParent"] is not None, answer)
    receipt = facts["byParent"]
    doc = receipt["evidence"]["campaignReturn"]
    writer.complete(doc)
    require(doc["exceptions"] == [], "unresolved exceptions in the combined return")
    digest(doc["checks"], "combined check digest")
    require(writer.attempt(doc) == sent and sent["expectedBase"] == subject["changedBase"]
            and sent["revision"] == subject["privateHead"] and doc["parent"] == subject["proposal"]["parent"]
            and doc["campaign"] == subject["proposal"]["campaign"] and doc["required"] == subject["required"]
            and set(doc["members"]) == set(subject["required"]), "combined return scope or head changed")
    digest(sent["freeze"], "freeze")
    digest(doc["review"], "combined review")
    require(sent["submission"] == "commit/" + key({k: v for k, v in doc.items() if k not in ("submission", "coverage", "replaces")}),
            "submission differs from the reviewed return")
    require(doc["kind"] == "canonical-return" and doc["membership"] == subject["membership"]
            and type(doc["generation"]) is int and doc["generation"] == subject["tenure"] and type(doc["edition"]) is int
            and all(doc[k] == subject["proposal"][k] for k in ("manager", "edition", "frozen")),
            "writer used another edition, manager or membership")
    for task, row in doc["members"].items():
        require(row["task"] == task and row["kind"] == "local-acceptance" and
                row["team"] == subject["assignments"][task], "wrong contribution for " + task)
        revision(row["revision"], "task revision")
        digest(row["review"], "task review")
        digest(row["checks"], "task checks")
    require(facts["landings"] == [receipt["submission"]], "expected one combined landing")


def compare(name, facts, subject, manifest, end, references):
    """A result names the run, whole subject and source build. Cross-component joins need more than a pass bit."""
    p, selected, grant = subject["proposal"], subject["selection"], subject["permission"]
    claim = key([selected["id"], p["edition"], p["frozen"], subject["contact"], subject["readiness"]])
    people = [m["owner"] for m in p["members"]]
    teams = sorted({m["team"] for m in p["members"]})
    if name == "registry":
        require(key(facts) == key(dict(enrolled=True, stoppedWrites=0, rollbackTested=True, journal=subject["journal"])),
                "registry or journal fence missing")
    elif name == "selection":
        require(facts["edition"] == selected["edition"], "Q119 · wrong edition")
        require(key(planning_selection.reference(facts)) == key(selected) and facts["use"] == "allocate"
                and facts["assignment"] == subject["contact"] and facts["claim"] == claim,
                "Q119 · selection, copy or readiness claim differs")
    elif name == "routes":
        require(facts["reference"] == key(selected) and facts["claim"] == claim and facts["manager"] == p["manager"]
                and facts["charter"] == key([manifest["objective"], subject["required"]]),
                "Q120 · parent, verified manager or charter differs")
    elif name == "protection":
        require(facts["membership"] == subject["membership"] and sorted(facts["protected"]) == sorted(campaigns.PROTECTIONS),
                "missing membership protection")
    elif name == "ordinary":
        require(facts["settled"] == teams and facts["parallel"] == subject["ordinaryPair"]
                and facts["duringCampaign"] is True, "prior rounds or parallel ordinary delivery unproven")
    elif name == "grant":
        require(key(facts["limits"]) == key(grant["limits"]), "wrong signed limits")
        require(facts["format"] == dispatch.FORMAT and key(facts["slot"]) == key(grant) and facts["manager"] == p["manager"]
                and facts["membership"] == subject["membership"] and facts["tenure"] == subject["tenure"]
                and type(facts["tenure"]) is int and type(facts["stopGeneration"]) is int
                and facts["stopGeneration"] == subject["stopGeneration"] and facts["revoked"] is False,
                "manager, permission slot, membership or stop changed")
    elif name == "software":
        expected = ["operator", "sender", p["manager"], *people, *subject["ordinaryPair"]]
        require(facts["bundles"] == dict.fromkeys(expected, subject["bundle"]) and facts["software"] == subject["software"]
                and facts["oldClientRefused"] is True, "operator, sender or reader build mismatch")
    elif name == "delivery":
        reads = facts["reads"]
        require(set(reads) == set(people) and len({digest(v, "read receipt") for v in reads.values()}) == 4
                and facts["reconciled"] is True, "each owner needs a distinct read and interruption settlement")
    elif name == "review":
        require(set(facts["reviews"]) == set(subject["required"]) and facts["secondStart"] is True,
                "missing paired review or second start")
        receipts = [digest(row[field], field + " receipt") for row in facts["reviews"].values()
                    for field in ("worker", "reviewer", "acceptance")]
        require(len(set(receipts)) == len(receipts), "repeated review or acceptance receipt")
    elif name == "outcomes":
        require(facts["editionDigest"] == p["frozen"] and facts["commission"] == campaign_queue.commission(p, subject["required"])
                and facts["required"] == subject["required"], "parent bytes and CAM-04 outcome map are not bound together")
    elif name in ("isolation", "retention", "restore"):
        require(facts.get("preservedHead") == subject["privateHead"], "missing or different preserved private head")
        if name == "isolation":
            require(facts["ordinarySyncExcluded"] is True and facts["reserved"] == teams, "private workspace isolation unproven")
        elif name == "retention":
            require(facts["survived"] == ["cleanup", "pause", "abandonment"] and facts["trialRefs"] is True
                    and facts["reserved"] == teams, "retention across cleanup and stop unproven")
        else:
            require(facts["backup"] == subject["backup"] and facts["journal"] == subject["journal"]
                    and all(facts[k] is True for k in ("cold", "vault", "ledger", "permissions", "queue", "uncertainWriterReconciled")),
                    "cold recovery or writer reconciliation unproven")
    elif name == "pause":
        require(facts["fenced"] == ["pause", "hold", "stop", "revocation", "expiry"] and facts["freshChecks"] is True,
                "pause or authority loss did not fence each effect")
    elif name == "correction":
        require(facts["base"] == subject["changedBase"] and facts["prior"] in campaign_integration.SETTLED
                and facts["team"] == subject["assignments"][facts["task"]], "correction needs one owner and settled prior return")
        digest(facts["review"], "correction review")
    elif name == "exclusion":
        require(key(facts) == key(dict(privateLandings=0, ordinaryPassed=True)), "private exclusion or ordinary control missing")
    elif name == "combined":
        combined(facts, subject)
    elif name == "release":
        require(facts["released"] == teams and facts["pending"] == [] and facts["ordinaryAgain"] == teams,
                "explicit release and ordinary ownership required for both pairs")
    elif name == "rehearsal":
        require(facts["producer"] == subject["producer"] and facts["standIns"] == [] and facts["gaps"] == [] and facts["demonstrates"] is True,
                "Q113 · stand-ins, gaps or no demonstration")
        require(facts["scenarios"] == dict.fromkeys(manifest["scenarios"], "shown"), "Q113 · scenario or ordinary comparison missing")
    elif name == "independent":
        who = digest(facts["verifier"], "independent reviewer")
        require(who not in [p["manager"], *people, *subject["ordinaryPair"], subject["producer"]]
                and facts["rechecked"] == references["rehearsal"]["sha256"], "Q113 needs independent verification of this result")
    elif name == "capture":
        require(key(facts) == key(dict(currentManifest=True, custody=True, redaction=True, withdrawals=True)),
                "current session capture and custody not established")
    elif name == "suite":
        required = {"whole", *manifest["tasks"].values()}
        require(set(facts["named"]) == required and campaign_integration.result(facts["named"]) == "passed",
                "required named check missing, skipped or failed")
        require(facts["omitted"] == [] and facts["slowDecision"] == "authorized and passed", "omitted checks or slower decision outstanding")
        digest(facts["decisionRecord"], "slower suite decision")
    elif name == "preview":
        require(facts["effectiveUntil"] == end and facts["stopped"] is False, "stop or expiry differs")
    else:
        raise ValueError("unknown result contract")


def observation(path, ref):
    filename = ref["file"]
    require(re.fullmatch(r"[a-zA-Z0-9_-]+[.]json", filename), "supply a sibling JSON result")
    source = path.parent / filename
    require(not source.is_symlink() and source.is_file(), "missing or redirected result")
    return document(source, ref["sha256"])


def check(path, at):
    manifest, packet = document(SOURCE), document(path)
    result = assess(manifest, packet, at, lambda ref: observation(path, ref))
    if packet["kind"] == "assessment":
        result["blockers"][:0] = inventory(manifest)
        if "rehearsal" not in packet["results"]:
            prior = manifest["partial"]
            try:
                # This recording moved after the manifest was pinned. Only its name is looked up, and only its new place is read.
                name = layout.planned(EARLIER) if prior["file"] == EARLIER else prior["file"]
                record = document(ROOT / name, prior["sha256"])
                scenario = record["scenario"] or "no scenario"
                version = record["versions"]["Q112"] or "missing"
                result["blockers"].append(f"Q113 prior sequence · {scenario}, {len(record['standIns'])} stand-ins, "
                                          f"Q112 version {version}. Replace with a demonstrated run.")
            except ERRORS:
                result["blockers"].append("Q113 prior sequence missing or changed. Supply its owner’s updated result.")
    return result


def assess(manifest, packet, at, load):
    """Compare one immutable packet. Only the caller opens the supplied references."""
    require(manifest["format"] == "campaign-pilot/1" and packet["format"] == "campaign-packet/1", "unknown packet version")
    require(packet["kind"] in ("assessment", "synthetic") and type(at) is int, "expected an evidence kind and integer UTC time")
    problems = []
    if packet["pin"] != manifest["pin"]:
        problems.append("Integrated test pin changed. Re-pin all owner results.")
    if packet["objective"] != key([manifest["objective"], manifest["tasks"], manifest["parallel"]]):
        problems.append("Select this separate exercise and its parallel ordinary delivery.")
    refs, subject, end = packet["results"], packet["subject"], None
    require(type(refs) is dict, "expected named evidence references")
    if set(refs) - manifest["checks"].keys():
        problems.append("Unexpected evidence outside this edition.")
    if subject is None:
        problems.append("No selected parent or current permission. Supply the Q119 and Q120 records.")
    else:
        try:
            end = resolve(manifest, subject, at)
        except ERRORS as error:
            problems.append(f"Scope · {error}")
    deadlines = []
    seen, reports = set(), {}
    scope = key([key(manifest), subject])
    for name, spec in manifest["checks"].items():
        owner = spec["component"]
        try:
            require(name in refs, "no result")
            row = load(refs[name])
            require(row["format"] == "campaign-result/1" and row["kind"] == packet["kind"]
                    and row["component"] == owner and row["check"] == name, "wrong source, kind or check")
            require(row["pin"] == manifest["pin"] and row["build"] == manifest["components"][owner]["build"], "stale build or pin")
            require(row["subject"] == scope, "different package, pilot scope or run")
            require(type(row["observed"]) is int and type(row["validUntil"]) is int and
                    row["observed"] <= at < row["validUntil"], "stale or future observation")
            receipt = digest(row["receipt"], "receipt")
            require(receipt not in seen and row["status"] == "passed", "repeated receipt or check did not pass")
            seen.add(receipt)
            deadlines.append(row["validUntil"])
            if end is not None:
                compare(name, row["facts"], subject, manifest, end, refs)
                reports[name] = row["facts"]
        except ERRORS as error:
            problems.append(f"{owner}/{name} · {error}. {spec['need']}")
    if {"combined", "review", "correction"} <= reports.keys():
        doc = reports["combined"]["byParent"]["evidence"]["campaignReturn"]
        repair = reports["correction"]
        if any(key(member) != reports["review"]["reviews"][task]["acceptance"] for task, member in doc["members"].items()):
            problems.append("Q146 · private acceptance differs from the combined receipt.")
        if doc["members"][repair["task"]]["review"] != repair["review"]:
            problems.append("Q111 · corrected review missing from the return.")
        if "suite" in reports and doc.get("checks") != key(dict(revision=doc["revision"], named=reports["suite"]["named"], result="passed")):
            problems.append("Q111 · combined check digest differs from the named checks on this revision.")
    return dict(kind=packet["kind"], pin=manifest["pin"], effectiveUntil=end, recheckAt=min([end, *deadlines]) if end else None,
                blockers=problems, activation=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path)
    parser.add_argument("--at", type=int, required=True, help="evaluation time in UTC Unix seconds")
    args = parser.parse_args()
    try:
        result = check(args.packet, args.at)
    except ERRORS as error:
        parser.exit(1, f"BLOCKED · unreadable packet or inventory · {error}\n")
    print("SYNTHETIC ONLY" if result["kind"] == "synthetic" else "OFFLINE ASSESSMENT", "· activation off ·", result["pin"])
    print(f"BLOCKED · {len(result['blockers'])} gaps" if result["blockers"] else "Evidence complete for review only")
    if result["effectiveUntil"] is not None:
        print("Effective end", result["effectiveUntil"], "· recheck by", result["recheckAt"])
    for problem in result["blockers"]:
        print("-", problem)
    return int(bool(result["blockers"]))


if __name__ == "__main__":
    raise SystemExit(main())
