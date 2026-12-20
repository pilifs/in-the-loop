"""Replay a merge round from its frozen discovery inputs and immutable queue records."""
import json
from pathlib import Path
import re
import subprocess
import tempfile

from factory_events import Events, Group, Java, digest, fields, key, merge
import factory_launch
import merge_intake
import project_pr
import round_plans
import rounds
import round_work

PAIR_FIELDS = "url kind before after method submittedHead targetTip"


def project(member):
    pins = member["revisions"]
    return dict(url=member["url"], kind="landed", before=pins["parent"], after=pins["fix"],
                **({"assessment": member["assessment"]} if member["assessment"] else {}))


def source_review(case, record):
    """A synchronous source handoff can predate the round that linked it."""
    import project_review
    import project_routing
    linked = record["existingIntake"]
    publication = linked["publication"]
    admission = json.loads((case.directory / "admission.json").read_bytes())
    if not (linked["case"] == admission["case"] == case.path and linked["entry"] == record["entry"]
            and linked["subscription"] == record["mergeIntake"]["subscription"]
            and linked["generation"] == admission["generation"] and admission["assessment"] == case.pair["assessment"]
            and admission["handoff"] == "source-handoff" and case.report["evidenceClass"] == "pinned-source"
            and admission["newProofJobs"] == admission["newSetupTasks"] == linked["newStarts"] == 0
            and case.report["claims"] == case.report["attempts"] == case.handoff["tasks"] == []
            and project_routing.digest(case.report["routing"]) == case.pair["routingSha256"]
            and publication["review"] == case.path + "/review.json"
            and publication["reviewSha256"] == linked["sourceReviewSha256"] == case.review_pin
            and project_review.matches_source_handoff(case.pair, case.report, admission, case.handoff,
                                                      case.plan, case.force["planSha256"])):
        raise ValueError("source handoff differs from the linked publication")
    return dict(generation=linked["generation"], newStarts=0, **fields(publication, "commit review reviewSha256"))


class SourceUnavailable(ValueError):
    """Neither the trusted copy nor the recorded commit supplied the linked review."""


def publication_files(root, directory, commit):
    """Read just the regular files used by the source and plan readers at one local pin."""
    from loop_review.pinned import LocalTree
    if not rounds.SHA.fullmatch(commit) or directory.is_absolute() or ".." in directory.parts:
        raise ValueError("invalid source publication")
    tree = LocalTree(root, commit)
    if tree.sha != commit:
        raise ValueError("different publication commit")
    names = {"comparison.json", "routing.json", "admission.json", "plan.json", "handoff.json", "review.json"}
    for path in tree.list_paths(str(directory)):
        name = str(Path(path).relative_to(directory))
        if name in ("routing-before.json", "routing-correction.json") or re.fullmatch(
                r"plan-revisions/(?:frozen|[0-9]+(?:\.plan)?)\.json", name):
            names.add(name)
    paths = sorted(str(directory / name) for name in names)
    if tree.regular_paths(paths) != set(paths):
        raise ValueError("missing source files")
    files = tree.read_many(paths)
    return {name: files[str(directory / name)] for name in names}


class Wave:
    """Use the settings on the saved declaration. Today's effort policy may differ."""

    def __init__(self, root, parent, wave):
        if not rounds.KEY.fullmatch(parent) or not rounds.ROUND.fullmatch(wave):
            raise ValueError("invalid merge wave")
        self.root = root
        self.folder = rounds.folder(parent, wave)
        self.plan = rounds.read_declaration(root, parent, wave)
        if not self.plan or (self.plan["parent"], self.plan["round"]) != (parent, wave):
            raise ValueError("missing matching round declaration")
        self.members = rounds.memberships(self.plan)
        self.pairs = {}
        self.requests = {}
        self.rosters = {}

    @classmethod
    def for_case(cls, case):
        link = dict(case.pair.get("mergeIntake") or {})
        if not link:
            raise ValueError("no merge wave recorded for this comparison. Use import-java without --workflow")
        parent, wave = link.pop("wave")
        slot = link.pop("slot")
        self = cls(case.root, parent, wave)
        member = next((m for m in self.members if m["slot"] == slot), None)
        pins = dict(parent=case.pair["before"], fix=case.pair["after"])
        if (not member or member.get("mergeIntake") != link or member["operation"] != "delegate"
                or member["url"] != case.pair["url"] or member["assessment"] != case.pair.get("assessment")
                or member["revisions"] != pins or case.plan["revisions"] != pins
                or (case.handoff is not None and
                    (case.handoff["revisions"] != pins or case.handoff["url"] != member["url"]))):
            raise ValueError("case does not match a delegated comparison")
        return self, member

    def select(self, group, position):
        link = merge_intake.checked_link(position.get("mergeIntake"))
        registration = (link["path"], link["sha256"])
        if registration not in self.requests:
            request = merge_intake.registration(self.root, link)
            if (request["parent"], str(request["round"])) != (self.plan["parent"], self.plan["round"]):
                raise ValueError("wrong wave registration")
            self.requests[registration] = request, {p["position"]: p for p in request["positions"]}
        request, positions = self.requests[registration]
        chosen = positions[position["position"]]
        repo = chosen["repository"]
        source = request["sources"][repo]
        if (registration, repo) not in self.rosters:
            self.rosters[registration, repo] = merge_intake.frozen_snapshot(self.root, source, request["at"])
        events, roster = self.rosters[registration, repo]
        # select reads only verified provider tapes. reopen would also consult the live gate.
        origin, pair = merge_intake.select(self.root, request, chosen, {repo: roster})
        if (any(link[k] != v for k, v in origin.items()) or position["url"] != pair["url"]
                or position["revisions"] != dict(parent=pair["before"], fix=pair["after"])):
            raise ValueError("registration selects a different discovery or revision pair")
        self.pairs[position["position"]] = fields(pair, PAIR_FIELDS)
        prior = None
        for e in events:
            if e["kind"] != "MergeObserved" or e["aggregate"] != link["merge"]:
                continue
            if e["supersedes"] != prior:
                raise ValueError("disconnected discovery history")
            observed = merge(group, e)
            if e["id"] == link["observation"]:
                break
            prior = e["id"]
        else:
            raise ValueError("missing selected observation")
        return group.add("merge-intake", key(link["sha256"], position["position"]), "MergeSelected",
                         dict(**link, position=position["position"], snapshot=source["digest"]), observed, at=request["at"])

    def membership(self, member, case=None):
        path = merge_intake.local(self.root, self.folder / "members" / (member["slot"] + ".json"))
        if not case and not path.is_file():
            return None, None
        raw = path.read_bytes()
        record = json.loads(raw)
        refused = record.get("refused")
        linked = record.get("existingIntake")
        if (("refused" in record and not refused) or ("existingIntake" in record and not linked)
                or (linked and (refused or member["operation"] != "delegate"))):
            raise ValueError("inconsistent membership decision")
        entry = None
        if member["operation"] == "delegate" and not refused:
            # Derive both names from the declaration, never from a possibly unrelated case on disk.
            pair = project(member)
            if record["case"] != str(project_pr.folder(pair)):
                pair["variant"] = "landed"
            entry = dict(name=project_pr.run_name(pair), project=str(project_pr.folder(pair)))
            if linked:
                member = dict(member, existingIntake=linked)
                if (linked["case"] != entry["project"] or linked["entry"] not in (None, entry["name"])
                        or linked["subscription"] != member["mergeIntake"]["subscription"] or linked["newStarts"] != 0
                        or not (linked["entry"] or linked["publication"])):
                    raise ValueError("existing intake identifies a different case")
                if linked.get("publication"):
                    publication(linked["publication"], linked["case"] + "/review.json")
                entry = None
        expected = rounds.membership_record(self.plan, member, entry, family=record["family"],
                                            admitted=record["admitted"], outcome=refused)
        if (any(record[k] != v for k, v in expected.items()) or record.get("settings") != expected.get("settings")
                or (case and (refused or record["entry"] != case.pair["entry"] or record["case"] != case.path))):
            raise ValueError("no matching admitted membership for this entry and case")
        return record, digest(raw)

    def check_pair(self, case, record):
        link = dict(record["mergeIntake"], wave=[record["parent"], record["round"]], slot=record["slot"])
        if (case.pair["mergeIntake"] != link or case.pair["entry"] != record["entry"]
                or fields(case.pair, PAIR_FIELDS) != self.pairs[record["position"]]):
            raise ValueError("case differs from its selected merge")

    def linked_source(self, record):
        directory = Path(record["case"])

        def read(root):
            case = Java(root, root / directory)
            case.read_review()
            self.check_pair(case, record)
            return source_review(case, record)

        # A trusted copy can be complete without Git. If any part has moved
        # on, apply the same Java checks to a single edition in isolation.
        try:
            return read(self.root)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError):
            pass
        commit = record["existingIntake"]["publication"]["commit"]
        try:
            files = publication_files(self.root, directory, commit)
            with tempfile.TemporaryDirectory() as scratch:
                for name, raw in files.items():
                    path = Path(scratch) / directory / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(raw)
                return read(Path(scratch))
        except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, subprocess.CalledProcessError) as exc:
            raise SourceUnavailable(f"cannot verify linked source review for {record['slot']} at {commit}. "
                                    "Restore the matching case files or the local publication commit.") from exc

    def release(self, group, selected, record, pin, case=None):
        linked = record.get("existingIntake")
        published_source = (linked and linked.get("sourceReviewSha256") and linked["publication"]
                            and linked["sourceReviewSha256"] == linked["publication"]["reviewSha256"])
        if linked and not published_source and case:
            raise ValueError("no verified source handoff for this linked owner")
        if case:
            self.check_pair(case, record)
        admitted = record["admitted"]
        data = fields(record, "case entry parent round slot position assessment attempt planSha256 requested")
        data.update(membershipSha256=pin, requestedSettings=record.get("settings"), **fields(admitted, "line epoch"))
        if "refused" in record:
            kind = "RoundMemberRefused"
        elif record["operation"] == "observe":
            kind = "RoundObservationRequested"
        elif linked and not published_source:
            # An earlier manual owner may still be working. No new run is admitted.
            kind = "RoundMemberLinked"
            data["existing"] = dict(newStarts=0, **fields(linked["publication"] or {}, "review reviewSha256 commit"))
        else:
            kind = "RoundMemberAdmitted"
            existing = None
            if linked:
                # An explicit Java import has already collected this case.
                # Never attach its judgments to a different review edition.
                existing = source_review(case, record) if case else self.linked_source(record)
            allowed = ("client model effort session handover handoverCompactAt proofMode generate generateClient "
                       "generateEffort generateKind generateSession generateCompactAt setup setupClient setupEffort")
            settings = {stage: fields(values, allowed) for stage, values in admitted.get("settings", {}).items()
                        if stage in ("generate", "setup", "domain")}
            data.update(existing=existing, settings=settings)
        return group.add("rounds", key(record["parent"], record["round"], record["slot"]), kind, data,
                         selected, at=admitted["at"])

    def observe(self, group, *, runs=False):
        selections = {p["position"]: self.select(group, p) for p in self.plan["positions"]}
        data = fields(self.plan, "parent round planSha256")
        slots = [fields(m, "position slot operation assessment attempt of") for m in self.members]
        declared = group.add("merge-rounds", key(data["parent"], data["round"]), "RoundDeclared",
                             dict(data, slots=slots), *selections.values())
        records, refs = {}, []
        for member in self.members:
            record, pin = self.membership(member)
            if record:
                records[member["slot"]] = record
                refs.append(self.release(group, selections[member["position"]], record, pin))
        results = merge_intake.local(self.root, self.folder / "results")
        paths = list(results.glob("*.json"))
        if paths:
            if len(paths) != 1 or len(records) != len(self.members):
                raise ValueError("one complete set of memberships required for a round seal")
            path = paths[0]
            raw = merge_intake.local(self.root, self.folder / "results" / path.name).read_bytes()
            seal = json.loads(raw)
            outcomes = self.verify_seal(records, seal, path.stem)
            receipt = digest(raw)
            group.add("round-results", self.plan["planSha256"], "RoundSealed",
                      dict(data, resultsSha256=receipt, sealSha256=path.stem, outcomes=outcomes,
                           **fields(seal, "family line")), declared, *refs, at=seal["sealedAt"])
            for member, ref, result in zip(self.members, refs, seal["members"], strict=True):
                round_work.observe(group, self.root, member, ref, receipt, result, seal["sealedAt"], check=runs)
        elif runs:
            raise ValueError("the round has no sealed run list")
        return declared

    def verify_seal(self, records, seal, pin):
        outcomes = {m["slot"]: m["outcome"] for m in seal["members"]}
        exposures = {m["slot"]: m["exposures"] for m in seal["members"] if m.get("exposures")}
        expected = rounds.results(self.plan, records, outcomes, family=seal["family"],
                                  at=seal["sealedAt"], line=seal["line"], exposures=exposures)
        if (pin != expected["sealSha256"] or any(v != seal.get(k) for k, v in expected.items())
                or any(r["family"] != seal["family"] for r in records.values())):
            raise ValueError("results differ from the declaration, memberships or seal")
        return [outcome(record, outcomes[slot]) for slot, record in records.items()]


def publication(evidence, path):
    if (evidence["review"] != path or not rounds.SHA.fullmatch(evidence["commit"])
            or not rounds.SHA256.fullmatch(evidence["reviewSha256"])):
        raise ValueError("result cites a different review")
    return fields(evidence, "review reviewSha256 commit")


def outcome(record, result):
    """A receipt cites a review edition. Only a separate Java import can supply its judgments."""
    state = result["state"]
    data = dict(slot=record["slot"], state=state)
    if record.get("refused"):
        if state != "refused" or result.get("why") != record["refused"].get("why"):
            raise ValueError("result differs from the recorded refusal")
    elif record["operation"] == "observe":
        if state not in ("observed", "refused"):
            raise ValueError("an observation cannot report a new execution")
    elif linked := record.get("existingIntake"):
        if state != "blocked":
            source = linked.get("sourceReviewSha256")
            if (state != ("reported" if source else "observed")
                    or (linked["publication"] and linked["publication"] != result["evidence"])
                    or (source and result["evidence"]["reviewSha256"] != source)):
                raise ValueError("different publication for an existing owner")
    elif state in ("observed", "refused"):
        raise ValueError("unexpected outcome for an admitted case")
    if state in ("reported", "observed"):
        evidence = result["evidence"]
        path = record["case"] + "/review.json" if record["case"] else record["origin"]["review"]
        if record["operation"] == "observe":
            if evidence["revisions"] != record["pinned"]:
                raise ValueError("observation cites different revisions")
            if evidence.get("foundBy") and evidence["review"] != path:
                pair = project(dict(record, revisions=record["pinned"]))
                path = str(project_pr.folder(pair) / "review.json")
                if path != evidence["review"]:
                    path = str(project_pr.folder(dict(pair, variant="landed")) / "review.json")
        data["evidence"] = publication(evidence, path)
    elif "evidence" in result:
        raise ValueError("unexpected evidence for an unreported member")
    return data


def record(root, plan, cli):
    history = factory_launch.destination(root, cli)
    wave = Wave(root, plan["parent"], plan["round"])
    if wave.plan["planSha256"] != plan["planSha256"]:
        raise ValueError("different local declaration")
    group = Group(history)
    wave.observe(group)
    return group.flush()


MEMBERS = {"RoundMemberAdmitted": "admitted", "RoundMemberRefused": "refused",
           "RoundObservationRequested": "observation requested", "RoundMemberLinked": "linked existing"}


def disposition(row):
    return "linked existing" if row["data"].get("existing") else MEMBERS[row["kind"]]


def discovery(selected, by_id):
    data = selected["data"]
    observed, = selected["inputs"]
    row = by_id[observed]
    if (selected["source"] != "merge-intake" or selected["kind"] != "MergeSelected"
            or row["source"] != "discovery/" + data["subscription"] or row["kind"] != "MergeObserved"
            or row["key"] != data["observation"] or data["merge"] != f'{data["subscription"]}:{row["data"]["number"]}'):
        raise ValueError("missing selected discovery")
    return row


# Both readers validate phase starts and collector receipts, even when
# the compact inventory only prints membership counts and the seal.
ROUND_EVENTS = dict(
    sources=("merge-rounds", "merge-intake", "rounds", "round-results", "round-work", "round-checks",
             "round-plans", "assembly", "assessments"),
    source_prefixes=("discovery/", "java/", "collector/"),
    kinds=("MergeObserved", "MergeSelected", "RoundDeclared", *MEMBERS, "RoundSealed",
           "RoundWorkReported", "RoundRunChecked", "PhaseStarted", "PhaseFinished", "AssessmentObserved",
           "RoundPlanLinked", "PlanRecorded", "ClaimRegistered", "ExecutionRecorded", "SetupAvailable", "JobCollected"),
)


def reports(rows, *, on_gap=None):
    """Only the seal can settle a member. Later assessments cannot change its chosen edition."""
    by_id = {r["id"]: r for r in rows if r["version"] == 1}
    work = round_work.index(by_id)
    plans = {}
    for plan in round_plans.index(by_id, on_gap=on_gap).values():
        plans.setdefault(plan["origin"]["membership"], []).append(fields(plan, "planSha256 registrations claims executions"))
    members, seals, reviews = {}, {}, {}
    for r in by_id.values():
        data = r["data"]
        if r["source"] == "rounds" and r["kind"] in MEMBERS:
            members[data["planSha256"], data["slot"]] = r
        elif (r["source"], r["kind"]) == ("round-results", "RoundSealed"):
            seals[r["key"]] = r
        elif (r["source"], r["kind"]) == ("assessments", "AssessmentObserved"):
            for ref in r["inputs"]:
                if ref in by_id and by_id[ref]["source"] == "rounds" and by_id[ref]["kind"] == "RoundMemberAdmitted":
                    reviews.setdefault((ref, data["case"], data["reviewSha256"]), []).append(r["id"])
    result = []
    for declared in by_id.values():
        if (declared["source"], declared["kind"]) != ("merge-rounds", "RoundDeclared"):
            continue
        data = declared["data"]
        plan = data["planSha256"]
        seal = seals.get(plan)
        selections = {by_id[i]["data"]["position"]: by_id[i] for i in declared["inputs"]}
        report = dict(**fields(data, "parent round planSha256"), declaration=declared["id"],
                      positions=len(selections), members=[], seal=None)
        refs = [declared["id"]]
        for index, slot in enumerate(data["slots"]):
            selected = selections[slot["position"]]
            observed = discovery(selected, by_id)
            row = dict(slot, merge=selected["data"]["merge"], discovery=observed["id"], selection=selected["id"],
                       membership=None, disposition=None, outcome=None)
            member = members.get((plan, slot["slot"]))
            if member:
                release = member["data"]
                if (member["inputs"] != [selected["id"]] or release["parent"] != data["parent"]
                        or release["round"] != data["round"] or release["position"] != slot["position"]):
                    raise ValueError("membership belongs to a different selection")
                refs.append(member["id"])
                row.update(membership=member["id"], disposition=disposition(member),
                           **fields(release, "case entry settings requestedSettings existing"))
                if member["id"] in plans:
                    row["plans"] = plans[member["id"]]
            if seal:
                outcome = seal["data"]["outcomes"][index]
                if not member or outcome["slot"] != slot["slot"]:
                    raise ValueError("unexpected sealed membership")
                row["outcome"] = outcome
                row["work"] = work.get((seal["data"]["resultsSha256"], member["id"]))
                if evidence := outcome.get("evidence"):
                    row["assessments"] = reviews.get((member["id"], row["case"], evidence["reviewSha256"]), [])
            report["members"].append(row)
        if seal:
            if (seal["inputs"] != refs or len(seal["data"]["outcomes"]) != len(report["members"])
                    or any(seal["data"][k] != data[k] for k in ("parent", "round", "planSha256"))):
                raise ValueError("seal does not include the whole round")
            report["seal"] = dict(event=seal["id"], at=seal["occurred"],
                                  **fields(seal["data"], "sealSha256 resultsSha256 family line"))
        result.append(report)
    return sorted(result, key=lambda r: (r["parent"], r["round"]))


def on_record(rows, parent=None, *, on_gap=None):
    for r in reports(rows, on_gap=on_gap):
        if not parent or r["parent"] == parent:
            yield dict(**fields(r, "parent round planSha256 positions"), members=len(r["members"]),
                       declaration=str(rounds.folder(r["parent"], r["round"]) / "declaration.json"),
                       released=sorted(m["slot"] for m in r["members"] if m["membership"]),
                       sealed=[r["seal"]["sealSha256"]] if r["seal"] else [])


def describe(reports):
    if not reports:
        print("No merge round recorded. Use import-round PARENT ROUND.")
    for report in reports:
        print(report["parent"], "round", report["round"], report["declaration"])
        for row in report["members"]:
            print(" ", row["merge"], row["slot"], row["operation"], row["disposition"] or "no membership recorded")
            print("    discovery", row["discovery"], "selection", row["selection"])
            if row["membership"]:
                print("    membership", row["membership"], row.get("entry") or "")
            for plan in row.get("plans", []):
                print("    Java plan", plan["planSha256"][:12], len(plan["claims"]), "claims")
                for reg in plan["registrations"]:
                    print("      revision", reg["revision"], reg["event"], "link", reg["link"])
                for execution in plan["executions"]:
                    print("      job", execution["job"], execution["count"], "rows",
                          "fulfilled" if execution["fulfilled"] else "unfulfilled", execution["event"])
            if outcome := row["outcome"]:
                print("    sealed", outcome["state"])
                if evidence := outcome.get("evidence"):
                    print("    review", evidence["reviewSha256"], "at", evidence["commit"])
                if row["work"]:
                    round_work.describe(row["work"])
                for ref in row.get("assessments", []):
                    print("    assessment", ref)
        print("  seal", report["seal"]["event"] if report["seal"] else "not recorded")
