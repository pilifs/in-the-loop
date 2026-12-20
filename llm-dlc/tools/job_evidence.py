"""Follow a collected result into Java judgments and the writer's review manifest."""
from collections import defaultdict

from attempt_events import measurement_key
import claim_events
from factory_events import fields, identity, key
import round_plans
import writer_events


def _worker(row, by_id):
    registration, result, *refs = row["inputs"]
    d, source = row["data"], row["source"]
    claim, receipt = by_id[registration], by_id[result]
    job, pin = d["job"], d["executionSha256"]
    if (claim["kind"] != "ClaimRegistered" or claim["source"] != source
            or any(claim["data"][k] != d[k] for k in ("claim", "planSha256"))
            or (receipt["source"], receipt["kind"]) != ("collector/" + job, "JobCollected")
            or row["key"] != key(job, pin, d["position"])):
        raise ValueError("worker observation differs from registration or collector")
    # The first adapter linked just registration and collector. Reimport
    # can add the execution without changing either earlier input.
    execution = identity(source, key("execution", job, pin))
    run = by_id.get(execution)
    if refs and (refs[0] != execution or not run):
        raise ValueError("worker cites another execution")
    if run and (run["kind"] != "ExecutionRecorded" or run["inputs"][0] != result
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
    if direct:
        yield "side", direct, side["conclusion"], side
    if caller := side.get("qualification"):
        native, target = caller["inputs"]
        if native not in direct or by_id[target]["data"]["kind"] != "caller-target":
            raise ValueError("different native observation or caller")
        yield "caller", [target], caller["status"], caller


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
                if census := observed.get("population"):
                    # The aggregate and its control need not be the same
                    # question as any individual selector. Keep their order.
                    selectors = [s["event"] for s in census["selectors"]]
                    if any(workers[i][0] != result for i in [*selectors, census["controlEvent"]]):
                        raise ValueError("selector and control must use the same collector result")
                    item["population"] = dict(selectors=selectors, **fields(census, "event control controlEvent"))
            yield result, item


def _reuse(row, by_id, results):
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
    for owner, peer, field in ((current, prior, "measurementsFrom"), (prior, current, "measurementsUsedBy")):
        if owner["id"] in results:
            link = dict(event=row["id"], job=peer["data"]["job"], result=peer["id"], execution=run["id"])
            results[owner["id"]].setdefault(field, []).append(link)


def connect(rows, groups):
    """Resolve within this cutoff only. One result can serve many assessments."""
    results = {r["event"]: r for g in groups for r in g["results"]}
    if not results:
        return
    by_id = {r["id"]: r for r in rows if r["version"] == 1}
    for (source, pin), plan in round_plans.index(by_id, include_unlinked=True).items():
        for run in plan["executions"]:
            if result := results.get(run["result"]):
                result.setdefault("plans", []).append(dict(case=source[5:], planSha256=pin, execution=run["event"],
                                                           **fields(plan, "origin registrations")))
    workers = {}
    for row in by_id.values():
        if not row["source"].startswith("java/"):
            continue
        if row["kind"] == "MeasurementReused":
            _reuse(row, by_id, results)
        if row["kind"] not in ("WorkerOutput", "CheckerExecuted"):
            continue
        ref, output = workers[row["id"]] = _worker(row, by_id)
        if ref in results:
            results[ref].setdefault("outputs", []).append(output)
    cited = defaultdict(list)
    for row in by_id.values():
        if not row["source"].startswith("java/") or row["kind"] not in writer_events.JUDGMENTS:
            continue
        case = row["source"][5:]
        data = row["data"]
        for ref, support in _support(row, by_id, workers):
            if ref not in results:
                continue
            judgment = dict(event=row["id"], case=case, **fields(data, "claim side reviewSha256"), **support)
            results[ref].setdefault("judgments", []).append(judgment)
            cited[ref, case, data["reviewSha256"]].append(row["id"])
    for edition in writer_events.review_editions(rows).values():
        for selected in edition["receipts"]:
            ref = selected["result"]
            if ref in results:
                # Inclusion in the manifest alone is not a claim judgment.
                matches = list(dict.fromkeys(cited.get((ref, edition["case"], edition["reviewSha256"]), [])))
                summary = fields(edition, "event case reviewSha256 repository revision submission generation")
                results[ref].setdefault("acceptedReviews", []).append(dict(summary, judgments=matches))


def describe(result, *, detailed):
    for plan in result.get("plans", []):
        print("    Java execution", plan["execution"], "plan", plan["planSha256"][:12], plan["case"])
        if origin := plan.get("origin"):
            print("      merge", origin["merge"], "membership", origin["membership"])
        for revision in plan["registrations"]:
            print("      matching revision", revision["revision"], "registration", revision["event"])
            if "link" in revision:
                print("        merge link", revision["link"])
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
            if "qualification" in item:
                print("        caller qualification", item["qualification"])
            if census := item.get("population"):
                print("       ", len(census["selectors"]), "selectors · control", census["control"],
                      census["controlEvent"], "via", census["event"])
            if "via" in item:
                print("        via", item["via"])
    for review in result.get("acceptedReviews", []):
        print("    selected for accepted review", review["reviewSha256"][:12], review["event"])
        print("     ", review["repository"], review["revision"], "·", len(review["judgments"]), "matching judgments")
