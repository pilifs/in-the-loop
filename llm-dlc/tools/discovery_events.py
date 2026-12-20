"""Record a bounded discovery journal and reopen the roster without provider or queue access."""
from pathlib import Path
import os

from factory_events import Events, Group, fields, identity, merge
import merge_discovery as discovery
from merge_provider import digest


def snapshot(group, events):
    """Preserve native order even if a workflow imported a particular merge first."""
    first = discovery.enrollment(events)
    repo = discovery.key(first["config"]["numericId"])
    source = "discovery/" + repo
    # A GitHub repository can have several independent enrollments.
    controls = source + "/" + first["id"]
    refs, latest, starts, polls = {}, {}, {}, set()
    action = previous = None
    for e in events:
        kind, native, cause = e["kind"], e["id"], e["cause"]
        if (e["schema"] != "itl-writer-event/v1" or e["repository"] != repo or native in refs
                or digest([repo, kind, e["aggregate"], cause]) != native):
            raise ValueError("foreign or repeated discovery receipt")
        if kind == "MergeObserved":
            n = e["number"]
            if e["supersedes"] != latest.get(n) or e["read"] not in starts or starts[e["read"]]["operation"] != "poll":
                raise ValueError("disconnected merge or poll")
            latest[n] = native
            previous = native
            refs[native] = merge(group, e)
            continue
        if e["aggregate"] != repo:
            raise ValueError("different discovery aggregate")
        data = fields(e, "cause at")
        inputs = []
        if kind == "MergeEnrollment":
            if refs or digest(e["config"]) != cause:
                raise ValueError("invalid enrollment")
            data["config"] = fields(e["config"], "provider numericId originalName baseBranches start cadenceSeconds overlapSeconds mode")
            data["source"] = fields(e["source"], "key sha256 at")
        elif kind == "MergeOperatorAction":
            if e["after"] != previous or digest([previous, e["at"], fields(e, "action reason start end")]) != cause:
                raise ValueError("disconnected operator decision")
            data.update(fields(e, "action start end after"))
            inputs = [refs[previous]]
            action = native
        elif kind == "MergeReadStarted":
            params = fields(e, "operation start end since pageSize at")
            if (digest([repo, params]) != cause or e["operation"] not in ("poll", "reconcile")
                    or e["afterAction"] != action):
                raise ValueError("invalid discovery read")
            data.update(params, afterAction=action)
            inputs = [refs[first["id"]], refs.get(action)]
            starts[cause] = e
        elif kind == "MergeReadFinished":
            start = starts.pop(cause, None)
            if not start or any(start[k] != e[k] for k in ("operation", "at", "start", "end", "pageSize")):
                raise ValueError("discovery result lacks its matching start")
            inputs = [refs[start["id"]]]
            data.update(fields(e, "operation start end since complete finishedAt watermark name closedRows retryAt "
                                  "populationDigest missing extra changedMergeTime confirmed"))
            if e["operation"] == "poll" and e["complete"]:
                for number, receipt in sorted(e["observations"].items()):
                    if latest.get(int(number)) != receipt:
                        raise ValueError("poll does not identify the observed merge")
                    inputs.append(refs[receipt])
                polls.add(native)
            if e["operation"] == "reconcile":
                for poll in e.get("polls", []):
                    if poll not in polls:
                        raise ValueError("unknown covering poll")
                    inputs.append(refs[poll])
            if not e["complete"]:
                # Provider failures can include arbitrary response text.
                data["reason"] = ("independent merge identities or timestamps differ"
                                  if any(e.get(k) for k in ("missing", "extra", "changedMergeTime"))
                                  else "incomplete discovery read")
        else:
            raise ValueError("unknown merge journal operation")
        refs[native] = group.add(controls, native, kind, data, *inputs, at=e.get("finishedAt", e["at"]))
        previous = native
    order = list(refs.values())
    return group.add("discovery-cuts", digest(order), "DiscoveryObserved",
                     dict(repository=repo, enrollment=first["id"], count=len(order)), *order)


def restore(group, folder, pin):
    journal = discovery.Journal(Path(":memory:"), writable=True)
    try:
        receipt = discovery.restore(journal, folder, pin)
        cut = snapshot(group, journal.events())
        group.add("discovery-exports", pin, "DiscoveryExportChecked",
                  fields(receipt, "repository snapshotDigest"), cut)
        return cut
    finally:
        journal.close()


def record(events, command):
    """The caller has released discovery's lock. Recording cannot settle a read."""
    cli = Path(os.environ["ITL_EVENT_CLI"])
    if not cli.is_absolute():
        raise ValueError("use an absolute ITL_EVENT_CLI")
    group = Group(Events(executable=cli))
    cut = snapshot(group, events)
    invoked = os.environ.get("ITL_EVENT_INVOCATION")
    if invoked:
        group.add("discovery-commands", digest([invoked, command, cut]), "DiscoveryChecked",
                  dict(command=command), invoked, cut)
    group.flush()


def status(rows, ident, start, end, at, cut=None):
    """Only comparable prefixes have a latest status. Backfills cannot rewind the cursor."""
    repo = discovery.key(ident)
    cuts = [r for r in rows if r["source"] == "discovery-cuts" and r["kind"] == "DiscoveryObserved"
            and r["data"]["repository"] == repo and (cut is None or cut == r["id"])]
    if not cuts:
        raise ValueError("no matching discovery cut for this repository")
    selected = max(cuts, key=lambda r: len(r["inputs"]))
    order = selected["inputs"]
    if any(r["inputs"] != order[:len(r["inputs"])] for r in cuts):
        raise ValueError("independent discovery histories, select --cut from " + ", ".join(r["id"] for r in cuts))
    if not order or digest(order) != selected["key"] or selected["data"]["count"] != len(order):
        raise ValueError("invalid discovery cut")
    by_id = {r["id"]: r for r in rows}
    events = []
    source = "discovery/" + repo
    for ref in order:
        row = by_id[ref]
        data = row["data"]
        if row["kind"] == "MergeObserved" and row["source"] == source:
            e = dict(at=row["occurred"], aggregate=f'{repo}:{data["number"]}',
                     facts=fields(data, "locator baseBranch head landing mergedAt upstreamUpdatedAt pin blocker"),
                     **fields(data, "number source supersedes read"))
        elif row["source"] == source + "/" + selected["data"]["enrollment"]:
            e = data
        else:
            raise ValueError("different discovery source")
        events.append(dict(e, kind=row["kind"], id=row["key"], repository=repo))
    first = discovery.enrollment(events)
    if first["id"] != selected["data"]["enrollment"] or first["config"]["numericId"] != ident:
        raise ValueError("different discovery enrollment")
    doc = discovery.view(events, start or first["config"]["start"], end or at, at)
    doc["history"] = dict(cut=selected["id"], receipts={e["id"]: ref for e, ref in zip(events, order)})
    for row in doc["rows"]:
        row["event"] = identity(source, row["receipt"])
    handoffs(doc, rows, by_id)
    return doc


def handoffs(doc, rows, by_id):
    """Enrich the roster only after computing coverage. A declared input grants no admission."""
    import round_events
    targets = {r["event"]: r for r in doc["rows"]}
    for r in targets.values():
        r.update(briefs=[], selections=[])
    selected = {}
    for row in rows:
        if row["version"] != 1:
            continue
        data = row["data"]
        if (row["source"], row["kind"]) == ("intake", "BriefAdmitted"):
            for ref in row["inputs"]:
                if ref in targets:
                    targets[ref]["briefs"].append(dict(event=row["id"], **fields(data, "name revision")))
        elif (row["source"], row["kind"]) == ("merge-intake", "MergeSelected"):
            if data["enrollment"] != doc["enrollmentReceipt"]:
                continue
            observed = round_events.discovery(row, by_id)
            if observed["id"] in targets:
                link = dict(event=row["id"], position=data["position"], members=[])
                selected[row["id"]] = link
                targets[observed["id"]]["selections"].append(link)
        elif row["source"] == "rounds" and row["kind"] in round_events.MEMBERS:
            ref, = row["inputs"]
            if ref in selected:
                selected[ref]["members"].append(dict(event=row["id"], disposition=round_events.disposition(row),
                                                      **fields(data, "parent round slot")))
