"""Read checked links between a merge admission and the Java plans registered for its case."""
from factory_events import fields, key


def _link(row, by_id):
    from merge_provider import digest
    from round_events import discovery

    membership, registration = row["inputs"]
    member, plan = by_id[membership], by_id[registration]
    data, admitted = row["data"], member["data"]
    selection, = member["inputs"]
    selected = by_id[selection]
    observed = discovery(selected, by_id)
    pins = data["revisions"]
    comparison = digest([plan["data"]["url"], pins["parent"], pins["fix"]])
    if (row["key"] != key(membership, registration)
            or (member["source"], member["kind"]) != ("rounds", "RoundMemberAdmitted")
            or admitted["existing"] or admitted["case"] != data["case"]
            or member["key"] != key(admitted["parent"], admitted["round"], admitted["slot"])
            or admitted["position"] != selected["data"]["position"] or selected["data"]["comparison"] != comparison
            or (plan["source"], plan["kind"]) != ("java/" + data["case"], "PlanRecorded")
            or plan["key"] != key("plan", data["revision"], data["planSha256"])
            or any(plan["data"][k] != data[k] for k in ("case", "revision", "planSha256"))):
        raise ValueError("registration belongs to a different merge admission")
    origin = dict(membership=membership, selection=selection, discovery=observed["id"],
                  merge=selected["data"]["merge"], **fields(admitted, "parent round slot"))
    return plan, origin


def index(by_id, *, include_unlinked=False, only=None):
    """Keep repeated revision positions, but count each execution once per set of bytes."""
    plans, links, revisions = {}, {}, {}
    for row in by_id.values():
        if (row["source"], row["kind"]) != ("round-plans", "RoundPlanLinked"):
            continue
        if only is not None and ("java/" + row["data"]["case"], row["data"]["planSha256"]) not in only:
            continue
        plan, origin = _link(row, by_id)
        if plan["id"] in links:
            raise ValueError("ambiguous admission for a registered plan")
        links[plan["id"]] = row, origin
    for plan in by_id.values():
        if plan["kind"] != "PlanRecorded" or not plan["source"].startswith("java/"):
            continue
        linked = links.get(plan["id"])
        if not linked and not include_unlinked:
            continue
        data = plan["data"]
        pin = data["planSha256"]
        ident = plan["source"], pin
        if only is not None and ident not in only:
            continue
        if plan["source"] != "java/" + data["case"] or plan["key"] != key("plan", data["revision"], pin):
            raise ValueError("registration belongs to a different case or plan")
        entry = plans.setdefault(ident, dict(planSha256=pin, registrations=[], executions=[]))
        registration = dict(event=plan["id"], revision=data["revision"])
        if linked:
            row, origin = linked
            if entry.setdefault("origin", origin) != origin:
                raise ValueError("ambiguous admission for a registered plan")
            registration["link"] = row["id"]
            if revisions.setdefault(ident, row["data"]["revisions"]) != row["data"]["revisions"]:
                raise ValueError("different comparison for identical plan bytes")
        entry["registrations"].append(registration)
        refs = plan["inputs"]
        if data["revision"]:
            previous, *refs = refs
            prior = by_id[previous]
            if (prior["source"] != plan["source"] or prior["kind"] != "PlanRecorded"
                    or prior["data"]["revision"] != data["revision"] - 1):
                raise ValueError("missing earlier registration")
        claims = []
        for ref in refs:
            claim = by_id[ref]
            if (claim["source"] != plan["source"] or claim["kind"] != "ClaimRegistered"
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
