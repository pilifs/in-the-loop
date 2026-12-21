"""Read checked links between a merge admission and the Java plans registered for its case."""
from factory_events import checked_link, fields, key


def _link(row, by_id, only):
    from merge_provider import digest
    from round_events import discovery

    data = row["data"]
    ident = "java/" + data["case"], data["planSha256"]
    if not isinstance(ident[1], str):
        raise ValueError("invalid plan reference")
    if only is not None and ident not in only:
        return None
    membership, registration = row["inputs"]
    member, plan = by_id[membership], by_id[registration]
    admitted = member["data"]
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
            or (plan["source"], plan["kind"]) != (ident[0], "PlanRecorded")
            or plan["key"] != key("plan", data["revision"], data["planSha256"])
            or any(plan["data"][k] != data[k] for k in ("case", "revision", "planSha256"))):
        raise ValueError("registration belongs to a different merge admission")
    claims = plan["inputs"][1:] if data["revision"] else plan["inputs"]
    # A mismatched merge pin invalidates the supplemental link. Missing
    # or mistyped claims invalidate the registration itself in index(),
    # even if the reader filtered out the unexpected source or kind.
    for ref in claims:
        claim = by_id.get(ref)
        if (claim and claim["source"] == ident[0] and claim["kind"] == "ClaimRegistered"
                and claim["data"]["revisions"] != pins):
            raise ValueError("merge revisions differ from the registered claims")
    origin = dict(membership=membership, selection=selection, discovery=observed["id"],
                  merge=selected["data"]["merge"], **fields(admitted, "parent round slot"))
    return ident, registration, origin


def _links(by_id, only, on_gap):
    # A return to the same bytes can have several positions. Conflicting
    # admissions for those bytes cannot be settled by journal order.
    candidates = {}
    for row in by_id.values():
        if (row["source"], row["kind"]) != ("round-plans", "RoundPlanLinked"):
            continue
        match = checked_link(row, _link, by_id, only, on_gap=on_gap)
        if match:
            ident, registration, origin = match
            candidates.setdefault(ident, []).append((registration, row, origin))
    links = {}
    for group in candidates.values():
        if len({origin["membership"] for _, _, origin in group}) == 1:
            links.update((ref, (row, origin)) for ref, row, origin in group)
        elif on_gap is None:
            raise ValueError("ambiguous admission for a registered plan")
        else:
            for _, row, _ in group:
                on_gap(row)
    return links


def index(by_id, *, include_unlinked=False, only=None, on_gap=None):
    """Keep repeated revision positions, but count each execution once per set of bytes."""
    links = _links(by_id, only, on_gap)
    plans, revisions = {}, {}
    sources = None if only is None else {source for source, _ in only}
    for plan in by_id.values():
        if plan["kind"] != "PlanRecorded" or not plan["source"].startswith("java/"):
            continue
        # A selected turn cannot refer to a registration from another
        # case. A missing digest within its own case is still ambiguous.
        if sources is not None and plan["source"] not in sources:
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
            entry["origin"] = origin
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
