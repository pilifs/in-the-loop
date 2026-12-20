"""Import bounded writer scans and rebuild consumer progress without a writer."""
from collections import defaultdict
import json
from pathlib import Path

from factory_events import digest, event, fields, identity, key


# No prompts, raw evidence, reasons, delivery detail, credentials or signatures.
_COMMON = ("schema repository aggregate cause command generation submission attempt producer "
           "before after candidate tree previous state revision handler run leg phase job "
           "case receipt receiptSha256 session sha256 status outcome reservation parent")
_BY_KIND = {
    "CommitLanded": "paths",
    "ViewPublished": "input registration receipts files requested",
    "DisclosureProjected": "private public selected",
    "ProjectionRequested": "handler",
    "JobReceiptObserved": "receipt",
}


def evidence_links(rows, records):
    """Choose earlier evidence by the exact version the writer observed.

    A second import preserves the inputs of the original observation. Later
    discoveries cannot retroactively become inputs to an earlier event.
    """
    receipts, reviews, prior = {}, defaultdict(list), {}
    for row in rows:
        source, kind, data = row["source"], row["kind"], row["data"]
        if row["version"] != 1:
            continue
        if kind == "JobCollected" and source.startswith("collector/"):
            if source == "collector/" + data["job"] and row["key"] == data["receiptSha256"]:
                receipts[data["job"], row["key"]] = row["id"]
        elif kind == "ClaimReviewed" and source.startswith("java/"):
            reviews["review/" + source[5:], data["reviewSha256"]].append(row["id"])
        elif source.startswith("writer/"):
            prior[source, row["key"]] = row["inputs"]
    links = {}
    for record in records:
        p = record["payload"]
        ident = p["id"]
        key = ("writer/" + p["repository"], ident)
        if key in prior:
            links[ident] = prior[key]
        elif p["kind"] in ("JobReceiptObserved", "ReviewEvidenceAvailable"):
            if ref := receipts.get((p.get("job"), p.get("receipt"))):
                links[ident] = [ref]
        elif p["kind"] == "ViewPublished" and p["aggregate"].startswith("review/"):
            pin = p.get("files", {}).get("review.json")
            if refs := reviews.get((p["aggregate"], pin)):
                links[ident] = refs
    return links


def snapshot(group, records, deliveries, *, links=None, live=False):
    """One complete scan in native sequence order, then a delivery state observation.

    links binds source IDs to earlier ITL inputs explicitly supplied by the caller.
    A receipt digest and a command ID are never treated as writer event IDs.
    """
    if not records:
        raise ValueError("expected an ordered writer scan")
    repository = records[0]["payload"]["repository"]
    source = "writer/" + repository
    seen, commands, attempts, commits = {}, {}, {}, {}
    projections, legs = {}, {}
    last = 0
    for row in records:
        p = row["payload"]
        seq, ident, kind = row["seq"], row["id"], row["kind"]
        if (type(seq) is not int or seq <= last or ident in seen or p["id"] != ident
                or p["kind"] != kind or p["repository"] != repository):
            raise ValueError("unexpected writer event identity or sequence")
        last = seq
        data = fields(p, _COMMON + " " + _BY_KIND.get(kind, ""))
        # Opaque source records may include private dictionaries even in
        # otherwise short fields. Keep only known structured references.
        data = {name: value for name, value in data.items()
                if isinstance(value, (str, int)) or name in ("files", "receipts", "selected")}
        if kind == "CommitLanded":
            data["paths"] = (p.get("evidence") or {}).get("changedPaths") or p.get("paths", [])
        if isinstance(p.get("payload"), dict):
            data["payload"] = fields(p["payload"], "run phase entry leg source digest registration receipts")
        inputs = list((links or {}).get(ident, ()))
        if kind in ("SubmissionSatisfied", "CommitLanded"):
            inputs.append(attempts.get(p.get("attempt")))
        elif kind == "ProjectionRequested":
            inputs.append(seen.get(p.get("cause")))
        elif kind in ("ReviewEvidenceAvailable", "JobReceiptObserved", "ViewPublished"):
            inputs.append(commits.get(p.get("revision")))
        elif kind == "DisclosureProjected":
            inputs.append(commits.get(p.get("private")))
        elif kind == "DisclosureDelivered":
            inputs.append(projections.get(p["generation"]))
        if kind in ("LaunchAgentLeg", "AgentLegStarted", "AgentLegEnded"):
            cause = p["cause"]
            inputs.extend([commands.get(cause), legs.get(cause)])
        if kind == "ViewPublished" and p.get("aggregate", "").startswith("review/"):
            inputs.append(commands.get(p.get("cause")))
        handle = group.add(source, ident, kind, dict(seq=seq, payload=data), *inputs, at=p.get("at"))
        seen[ident] = handle
        if kind == "SubmissionRecorded":
            attempts[p["attempt"]] = handle
        if kind == "CommitLanded":
            commits[p["after"]] = handle
        if kind in ("LaunchAgentLeg", "AgentLegStarted"):
            legs[p["cause"]] = handle
        if kind == "DisclosureProjected":
            projections[p["generation"]] = handle
        if p.get("command"):
            commands[p["command"]] = handle
    rows = [fields(d, "event kind consumer state tries") for d in deliveries]
    if len({(d["consumer"], d["event"]) for d in rows}) != len(rows):
        raise ValueError("duplicate delivery")
    if any(d["event"] not in seen for d in rows):
        raise ValueError("delivery outside supplied scan")
    cutoff = key(repository, last, ident, rows)
    data = dict(source=source, through=last, deliveries=rows)
    # The view covers this exact set, including any unserved request.
    parents = list(seen.values())
    if live:
        group.flush()
        return group.history.emit(event("writer-progress", cutoff, "DeliveriesObserved", data, inputs=parents))
    return group.add("writer-progress", cutoff, "DeliveriesObserved", data, *parents)


def progress(rows, consumer=None):
    """Same consumer contract as Ledger.consumer_progress on one immutable cut."""
    cuts = [row for row in rows if row["source"] == "writer-progress" and row["kind"] == "DeliveriesObserved"]
    if not cuts or len({r["data"]["source"] for r in cuts}) != 1:
        raise ValueError("select one recorded writer")
    latest = cuts[-1]
    cut = latest["data"]
    included = set(latest["inputs"])
    scans = [{"id": r["key"], "kind": r["kind"], **r["data"]} for r in rows
             if r["id"] in included and r["source"] == cut["source"] and r["version"] == 1]
    if len(scans) != len(included) or latest["version"] != 1:
        raise ValueError("unsupported or incomplete writer scan")
    scans.sort(key=lambda r: r["seq"])
    if not scans or scans[-1]["seq"] != cut["through"]:
        raise ValueError("writer cutoff does not match included events")
    order = {r["id"]: r["seq"] for r in scans}
    deliveries = sorted((d for d in cut["deliveries"] if not consumer or consumer == d["consumer"]),
                        key=lambda d: (order[d["event"]], d["consumer"]))
    work = defaultdict(list)
    if consumer:
        work[consumer] = []
    for delivery in deliveries:
        work[delivery["consumer"]].append(delivery)
    consumers = []
    for name, items in sorted(work.items()):
        outstanding = [d for d in items if d["state"] != "done"]
        first = outstanding[0] if outstanding else None
        prefix = items[:items.index(first)] if first else items
        consumers.append(dict(consumer=name, outstanding=len(outstanding),
                              observedThrough=items[-1]["event"] if items else None,
                              nextOutstanding=first["event"] if first else None,
                              settledThrough=prefix[-1]["event"] if prefix else None))
    from viewer_export.ledger_reader import coalesce_ledger_events
    return dict(consumers=consumers, deliveries=deliveries, through=cut["through"],
                invalidations=coalesce_ledger_events(scans))


def disclosure(group, guard, selected_input):
    """Keep the precise decision version private. Only a delivery binds released bytes."""
    from commit_writer import key as writer_key
    repository = guard.authority.baseline()["repository"]
    states = {}
    links = {}
    for record in guard.history():
        decision = record.get("decision")
        if not decision:
            continue
        unit = record["unit"]
        data = fields(decision, "policy pin producer inputs state")
        data.update(unit=unit, generation=record["generation"], action=record["action"],
                    manifest=writer_key(decision["outputs"]))
        generation = record["generation"]
        ref = group.add("disclosure", key(repository, generation), "DisclosureDecision",
                        data, selected_input.get(unit), at=record["at"])
        states.setdefault(unit, []).append((decision, generation, ref))
        links["DisclosureChanged", generation] = ref
    with guard.authority.ledger() as ledger:
        selections = {}
        for projection in ledger.lookup():
            if projection["kind"] == "DisclosureProjected":
                selections[projection["generation"], projection["public"]] = projection["selected"]
        receipts = ledger.db.execute("SELECT id,body FROM disclosure_receipts ORDER BY rowid")
        for ident, raw in receipts:
            receipt = json.loads(raw)
            body = receipt["body"]
            if writer_key(body) != ident:
                raise ValueError("unexpected delivery receipt")
            selected = selections.get((body["generation"], body["commit"]))
            if selected is None or writer_key(selected) != body["dependencies"]:
                raise ValueError("delivery lacks its exact disclosure selection")
            current = [matches[-1] for unit in selected
                       if (matches := [v for v in states.get(unit, []) if v[1] <= body["generation"]])]
            support = [ref for d, _, ref in current if d["state"] == "clear"
                       and any(body["outputs"].get(p) == pin for p, pin in d["outputs"].items())]
            links["DisclosureDelivered", ident] = group.add(
                "destination", ident, "EvidenceDelivered",
                fields(body, "destination policy outputs generation commit dependencies"),
                *support, at=receipt["deliveredAt"])
    return links


def finding(group, ident, history, *inputs):
    from finding_decisions import verify_history
    verify_history(ident, history)
    previous = None
    for revision in history:
        data = fields(revision["proposal"], "action review public withdrawn")
        previous = group.add("findings", revision["revision"], "FindingAssessed",
                             dict(**data, subject=ident, evidenceSha256=revision["evidenceSha256"]),
                             previous, *inputs, at=revision["at"])
    return previous


def refresh(history, destination):
    """Explicitly install a private projection. Read only through the triggering snapshot."""
    def update(row, request):
        rows = history.read()
        stop = next(i for i, r in enumerate(rows) if r["id"] == identity(row["source"], row["key"]))
        view = progress(rows[:stop + 1])
        raw = json.dumps(view, sort_keys=True).encode()
        path = Path(destination)
        temporary = path.with_suffix("." + request)
        with temporary.open("xb") as f:
            temporary.chmod(0o600)
            f.write(raw)
        temporary.replace(path)
        return dict(through=view["through"], sha256=digest(raw))
    history.subscribe("writer-progress", "DeliveriesObserved", "consumer-progress", update)

