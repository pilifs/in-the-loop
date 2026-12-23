"""Follow a collected result into Java judgments and the writer's review manifest."""
from collections import defaultdict

from attempt_events import measurement_key
import claim_events
from factory_events import checked_link, fields, identity, key
import writer_events


def _worker(row, by_id, rejected):
    registration, result, *refs = row["inputs"]
    d, source = row["data"], row["source"]
    claim, receipt = by_id[registration], by_id[result]
    job, pin = d["job"], d["executionSha256"]
    if (claim["kind"] != "ClaimRegistered" or claim["source"] != source
            or any(claim["data"][k] != d[k] for k in ("claim", "planSha256"))
            or (receipt["source"], receipt["kind"]) != ("collector/" + job, "JobCollected")
            or receipt["data"]["job"] != job or receipt["key"] != receipt["data"]["receiptSha256"]
            or d["side"] not in ("parent", "fix") or not isinstance(d["kind"], str)
            or type(d["position"]) is not int or d["position"] < 0
            or row["key"] != key(job, pin, d["position"])):
        raise ValueError("worker observation differs from registration or collector")
    # The first adapter linked just registration and collector. Reimport
    # can add the execution without changing either earlier input.
    execution = identity(source, key("execution", job, pin))
    run = by_id.get(execution)
    if refs and (refs[0] != execution or not run or len(refs) > 2):
        raise ValueError("worker cites another execution")
    if len(refs) == 2 and (d["kind"] != "finite" or refs[1] != identity(source, measurement_key(job, pin))
                           or refs[1] in rejected or by_id[refs[1]]["kind"] != "MeasurementReused"):
        raise ValueError("worker cites another measurement")
    if run and (run["kind"] != "ExecutionRecorded" or run["inputs"][0] != result
                or d["position"] >= run["data"]["count"]
                or any(run["data"][k] != d[k] for k in ("planSha256", "executionSha256", "job"))):
        raise ValueError("worker and execution cite different evidence")
    return result, dict(event=row["id"], registration=registration, execution=execution if run else None,
                        observation=row["kind"], **fields(d, "claim side kind"))


def _judgment(row, by_id, workers):
    """Yield the exact worker inputs by role, without walking registration ancestry."""
    refs = row["inputs"][1:]
    d = row["data"]
    if row["kind"] == "PairedClaimReviewed":
        if ([by_id[i]["data"]["side"] for i in refs] != ["parent", "fix"]
                or any(by_id[i]["data"]["job"] != d["job"] or by_id[i]["data"]["kind"] != "finite" for i in refs)):
            raise ValueError("pair cites different observations")
        yield "pair", refs, d["status"], None
        return
    side = claim_events.reviewed(row, by_id)
    if side["conclusion"] == "withheld at admission":
        # An older side can cite several ungraded attempts. Only the
        # separate admission decision identifies the one that was used.
        if decision := side.get("admission"):
            yield "admission", decision["inputs"], side["conclusion"], decision
        return
    direct = [i for i in refs if i in workers]
    if not direct and (side["conclusion"] != "open" or d.get("receipt")):
        raise ValueError("review lacks worker evidence")
    if direct:
        yield "side", direct, side["conclusion"], side
    if caller := side.get("qualification"):
        native, target = caller["inputs"]
        if native not in direct or by_id[target]["data"]["kind"] != "caller-target":
            raise ValueError("different native observation or caller")
        yield "caller", [target], caller["status"], caller


def _checked_support(row, by_id, workers, rejected):
    d = row["data"]
    pin, name = d["reviewSha256"], d["claim"]
    if row["kind"] == "ClaimReviewed":
        if d["side"] not in ("parent", "fix") or not isinstance(d["conclusion"], str):
            raise ValueError("invalid side or conclusion")
        occurrence = key(pin, name, d["side"])
    elif row["kind"] == "PairedClaimReviewed":
        occurrence = key("pair", pin, name)
    else:
        occurrence = key("reassess", pin, name)
    if (not isinstance(pin, str) or row["key"] != occurrence
            or any(i in rejected or i not in by_id for i in row["inputs"])):
        raise ValueError("different review occurrence or missing observation")
    # A side can yield a native measurement before checking its caller.
    # Attach nothing until all of the cited roles have passed.
    return list(_support(row, by_id, workers))


def _support(row, by_id, workers):
    registration = row["inputs"][0]
    d = row["data"]
    claim = by_id[registration]
    if (claim["kind"] != "ClaimRegistered" or claim["source"] != row["source"]
            or any(claim["data"][k] != d[k] for k in ("claim", "planSha256"))):
        raise ValueError("review belongs to another claim")
    if row["kind"] == "ClaimReassessed":
        # These jobs use separate measurement and inspection formats. Do
        # not assign the later verdict to the original observation jobs.
        assessment = claim_events.reassessment(row, by_id)
        fresh = assessment.get("freshObservation") or {}
        for role, ref in (("measurement", fresh.get("event")), ("inspection", assessment.get("replacement"))):
            if not ref:
                continue
            evidence = by_id[ref]
            result = by_id[evidence["inputs"][0]]
            if (result["source"], result["kind"]) != ("collector/" + evidence["data"]["job"], "JobCollected"):
                raise ValueError("supplemental job differs from its receipt")
            yield result["id"], dict(role=role, status=d["verdict"], inputs=[ref])
        return
    for role, refs, status, observed in _judgment(row, by_id, workers):
        detail = observed.get("retained") if role == "side" else observed
        grouped = defaultdict(list)
        for ref in refs:
            result, worker = workers[ref]
            if (worker["claim"] != d["claim"] or (role != "pair" and worker["side"] != d["side"])
                    or (detail and detail["job"] != by_id[ref]["data"]["job"])):
                raise ValueError("review cites another worker")
            if detail and "origin" in detail:
                # A sibling assessment may explicitly reuse the original job.
                original = by_id[ref]
                origin = detail["origin"]
                if (original["source"] != "java/" + origin["case"]
                        or original["data"]["planSha256"] != origin["planSha256"]
                        or detail["receiptSha256"] != by_id[result]["key"]
                        or worker["execution"] not in by_id[detail["event"]]["inputs"]):
                    raise ValueError("different retained execution")
            elif worker["registration"] != registration:
                raise ValueError("review and worker cite different registrations")
            grouped[result].append(ref)
        if role == "pair" and len(grouped) != 1:
            raise ValueError("pair must use the same collector result")
        for result, inputs in grouped.items():
            item = dict(role=role, status=status, inputs=inputs)
            if detail:
                item["via"] = detail["event"]
            if role == "side":
                if "formalConclusion" in observed:
                    item["formalConclusion"] = observed["formalConclusion"]
                if caller := observed.get("qualification"):
                    item["qualification"] = caller["event"]
                if recheck := observed.get("recheck"):
                    item["recheck"] = recheck
                if selector := observed.get("selectorQualification"):
                    item["selectorQualification"] = selector["event"]
                if census := observed.get("population"):
                    # The aggregate and its control need not be the same
                    # question as any individual selector. Keep their order.
                    selectors = [s["event"] for s in census["selectors"]]
                    if any(workers[i][0] != result for i in [*selectors, census["controlEvent"]]):
                        raise ValueError("selector and control must use the same collector result")
                    item["population"] = dict(selectors=selectors, **fields(census, "event control controlEvent"))
            yield result, item


def _reuse(row, by_id):
    """Link measurement bytes to their owner, even if only one job was requested."""
    d = row["data"]
    run, prior = (by_id[i] for i in row["inputs"])
    current = by_id[run["inputs"][0]]
    if (row["key"] != measurement_key(d["job"], d["executionSha256"])
            or (run["source"], run["kind"]) != (row["source"], "ExecutionRecorded")
            or any(run["data"][k] != d[k] for k in ("job", "executionSha256", "planSha256"))
            or (current["source"], current["kind"]) != ("collector/" + d["job"], "JobCollected")
            or d["job"] == d["measuredBy"]
            or (prior["source"], prior["kind"]) != ("collector/" + d["measuredBy"], "JobCollected")
            or prior["key"] != d["receiptSha256"]):
        raise ValueError("measurement reuse differs from original or consuming job")
    return current, prior, run["id"]


def _observations(by_id, only):
    java = [r for r in by_id.values() if r["source"].startswith("java/")]
    if only is None:
        return java
    # A reassessment can cite another plan's judgment, which in turn
    # cites its own workers. Inputs always point to earlier events.
    needed = set()
    selected = []
    for row in reversed(java):
        pin = row["data"].get("planSha256")
        if row["id"] in needed or (isinstance(pin, str) and (row["source"], pin) in only):
            selected.append(row)
            needed.update(row["inputs"])
    selected.reverse()
    return selected


def registered_plans(by_id, *, only=None):
    """Keep repeated revision positions, but count each execution once per set of bytes."""
    plans, revisions = {}, {}
    sources = None if only is None else {source for source, _ in only}
    for plan in by_id.values():
        if plan["kind"] != "PlanRecorded" or not plan["source"].startswith("java/"):
            continue
        # A selected turn cannot refer to a registration from another
        # case. A missing digest within its own case is still ambiguous.
        if sources is not None and plan["source"] not in sources:
            continue
        data = plan["data"]
        pin = data["planSha256"]
        ident = plan["source"], pin
        if only is not None and ident not in only:
            continue
        if plan["source"] != "java/" + data["case"] or plan["key"] != key("plan", data["revision"], pin):
            raise ValueError("registration belongs to a different case or plan")
        entry = plans.setdefault(ident, dict(planSha256=pin, registrations=[], executions=[]))
        entry["registrations"].append(dict(event=plan["id"], revision=data["revision"]))
        refs = plan["inputs"]
        if data["revision"]:
            previous, *refs = refs
            prior = by_id[previous]
            if (prior["source"] != plan["source"] or prior["kind"] != "PlanRecorded"
                    or prior["data"]["revision"] != data["revision"] - 1):
                raise ValueError("missing earlier registration")
        claims = []
        for ref in refs:
            claim = by_id.get(ref)
            if (not claim or claim["source"] != plan["source"] or claim["kind"] != "ClaimRegistered"
                    or any(claim["data"][k] != data[k] for k in ("case", "planSha256"))
                    or revisions.setdefault(ident, claim["data"]["revisions"]) != claim["data"]["revisions"]):
                raise ValueError("claim differs from the registered plan")
            claims.append(dict(event=ref, claim=claim["data"]["claim"]))
        if entry.setdefault("claims", claims) != claims:
            raise ValueError("different claims for identical plan bytes")
    if not plans:
        return plans
    for row in by_id.values():
        if row["kind"] != "ExecutionRecorded" or not row["source"].startswith("java/"):
            continue
        if sources is not None and row["source"] not in sources:
            continue
        data = row["data"]
        ident = row["source"], data.get("planSha256")
        entry = plans.get(ident)
        if not entry:
            continue
        result, setup = (by_id[i] for i in row["inputs"])
        registration = entry["registrations"][0]
        job = data["job"]
        if (row["key"] != key("execution", job, data["executionSha256"])
                or (result["source"], result["kind"]) != ("collector/" + job, "JobCollected")
                or result["data"]["job"] != job or result["key"] != result["data"]["receiptSha256"]
                or (setup["source"], setup["kind"]) != (row["source"], "SetupAvailable")
                or setup["data"]["revisions"] != revisions.get(ident)
                or setup["data"]["url"] != by_id[registration["event"]]["data"]["url"]
                or setup["key"] != data["handoffSha256"]):
            raise ValueError("execution differs from its collector or setup")
        entry["executions"].append(dict(event=row["id"], result=result["id"], **fields(data, "job count fulfilled")))
    return plans


class Evidence:
    """Check job evidence once for the projections that share a cutoff."""

    def __init__(self, by_id, *, on_gap, only=None):
        self.workers, self.reuse, self.judgments = {}, {}, {}
        rejected = set()
        java = _observations(by_id, only)
        for row in java:
            ref = row["id"]
            if row["kind"] == "MeasurementReused":
                entry = self.reuse
                value = checked_link(row, _reuse, by_id, on_gap=on_gap)
            elif row["kind"] in ("WorkerOutput", "CheckerExecuted"):
                entry = self.workers
                value = checked_link(row, _worker, by_id, rejected, on_gap=on_gap)
            else:
                continue
            if value is None:
                rejected.add(ref)
            else:
                entry[ref] = value
        for row in java:
            if row["kind"] not in writer_events.JUDGMENTS:
                continue
            links = checked_link(row, _checked_support, by_id, self.workers, rejected, on_gap=on_gap)
            if links is None:
                rejected.add(row["id"])
            else:
                self.judgments[row["id"]] = links
        self.rows = {i: r for i, r in by_id.items() if i not in rejected} if rejected else by_id

    @classmethod
    def for_plans(cls, by_id, *, on_gap, only=None, include_plans=True):
        evidence = cls(by_id, on_gap=on_gap, only=only)
        evidence.plans = registered_plans(evidence.rows, only=only) if include_plans else {}
        evidence.editions = writer_events.review_editions(evidence.rows.values(), judgments=evidence.judgments,
                                                         on_gap=on_gap)
        return evidence


def connect(rows, groups, *, on_gap=None):
    """Resolve within this cutoff only. One result can serve many assessments."""
    results = {r["event"]: r for g in groups for r in g["results"]}
    if not results:
        return None
    evidence = Evidence.for_plans({r["id"]: r for r in rows if r["version"] == 1}, on_gap=on_gap)
    by_id = evidence.rows
    for (source, pin), plan in evidence.plans.items():
        for run in plan["executions"]:
            if result := results.get(run["result"]):
                result.setdefault("plans", []).append(dict(case=source[5:], planSha256=pin, execution=run["event"],
                                                           registrations=plan["registrations"]))
    # Keep the original journal order across worker and reuse observations.
    for event in by_id:
        if event in evidence.reuse:
            current, prior, execution = evidence.reuse[event]
            for owner, peer, field in ((current, prior, "measurementsFrom"), (prior, current, "measurementsUsedBy")):
                if owner["id"] in results:
                    link = dict(event=event, job=peer["data"]["job"], result=peer["id"], execution=execution)
                    results[owner["id"]].setdefault(field, []).append(link)
        elif event in evidence.workers:
            ref, output = evidence.workers[event]
            if ref in results:
                results[ref].setdefault("outputs", []).append(output)
    cited = defaultdict(list)
    for event, links in evidence.judgments.items():
        row = by_id[event]
        case = row["source"][5:]
        data = row["data"]
        for ref, support in links:
            if ref not in results:
                continue
            judgment = dict(event=row["id"], case=case, **fields(data, "claim side reviewSha256"), **support)
            results[ref].setdefault("judgments", []).append(judgment)
            cited[ref, case, data["reviewSha256"]].append(row["id"])
    for edition in evidence.editions.values():
        for selected in edition["receipts"]:
            ref = selected["result"]
            if ref in results:
                # Inclusion in the manifest alone is not a claim judgment.
                matches = list(dict.fromkeys(cited.get((ref, edition["case"], edition["reviewSha256"]), [])))
                summary = fields(edition, "event case reviewSha256 repository revision submission generation")
                results[ref].setdefault("acceptedReviews", []).append(dict(summary, judgments=matches))
    return evidence


def describe(result, *, detailed):
    for plan in result.get("plans", []):
        print("    Java execution", plan["execution"], "plan", plan["planSha256"][:12], plan["case"])
        for revision in plan["registrations"]:
            print("      matching revision", revision["revision"], "registration", revision["event"])
    for field, label in (("measurementsFrom", "measured by"), ("measurementsUsedBy", "measurements reused by")):
        for link in result.get(field, []):
            print("    ", label, link["job"], "→", link["result"], "via", link["event"])
    outputs = result.get("outputs", [])
    if outputs or "judgments" in result:
        print("   ", len(outputs), "worker rows ·", len(result.get("judgments", [])), "recorded judgments")
    if detailed:
        for worker in outputs:
            print("     ", worker["claim"], worker["side"], worker["kind"], worker["event"])
        previous = None
        for item in result.get("judgments", []):
            edition = item["case"], item["reviewSha256"]
            if previous != edition:
                print("    review", edition[1][:12], edition[0])
                previous = edition
            formal = " · formal " + item["formalConclusion"] if "formalConclusion" in item else ""
            role = item.get("side", "")
            if item["role"] != "side":
                role = (role + " " + item["role"]).strip()
            if item["role"] in ("measurement", "inspection"):
                role += " · reassessed"
            print("     ", item["claim"], role, item["status"] + formal, item["event"])
            if "selectorQualification" in item:
                print("        selector qualification", item["selectorQualification"])
            if "qualification" in item:
                print("        caller qualification", item["qualification"])
            if census := item.get("population"):
                print("       ", len(census["selectors"]), "selectors · control", census["control"],
                      census["controlEvent"], "via", census["event"])
            if "via" in item:
                print("        via", item["via"])
    for review in result.get("acceptedReviews", []):
        print("    selected for accepted review", review["reviewSha256"][:12], review["event"])
        print("     ", review["repository"], review.get("revision", "unknown revision"),
              "·", len(review["judgments"]), "matching judgments")
