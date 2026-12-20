"""Record a bounded discovery journal and reopen the roster without provider or queue access."""
from pathlib import Path
import os

from factory_events import Events, Group, event, fields, identity, merge
import factory_launch
import merge_discovery as discovery
from merge_provider import digest


def snapshot(group, events):
    """Preserve native order even if a workflow imported a particular merge first."""
    start_index = len(group.rows)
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
    return _cut(group, start_index, list(refs.values()), repo, first["id"])


# Fixed boundaries make retries independent of which earlier exports or
# polls happened to arrive first. Never treat an unfinished page as a cut.
PAGE = 64
_BODY = "source key kind version occurred inputs data"


def _page(previous, enrollment, count, rows):
    # A native ID alone does not pin the result of a poll. Commit to all
    # permitted fields as well, so a changed outcome cannot reuse this page.
    refs = [identity(r["source"], r["key"]) for r in rows]
    data = dict(enrollment=enrollment, count=count,
                sha256=digest([fields(r, _BODY) for r in rows]))
    inputs = ([previous] if previous else []) + refs
    return event("discovery-pages", digest([data, inputs]), "DiscoveryPage", data, inputs=inputs)


def _match(row, expected):
    return (row is not None and not row.get("stdout") and fields(row, _BODY) == expected
            and row["id"] == identity(expected["source"], expected["key"]))


class HistoryError(Exception):
    """A verified source scan could not be compared to the local journal."""


def _existing(history, probes):
    # Only a writer can reconcile an interrupted append. A failed read
    # gets one such recovery attempt before we require a checked lookup.
    try:
        try:
            return history.lookup(probes)
        except ValueError:
            history.append([])
            return history.lookup(probes)
    except (OSError, ValueError) as exc:
        raise HistoryError(str(exc)) from exc


def _cut(group, start, order, repo, enrollment):
    key = digest(order)
    meta = dict(repository=repo, enrollment=enrollment, count=len(order))
    if len(order) < PAGE:
        return group.add("discovery-cuts", key, "DiscoveryObserved", meta, *order)

    pages = []
    previous = None
    for end in range(PAGE, len(order) + 1, PAGE):
        page = _page(previous, enrollment, end, group.rows[start + end - PAGE:start + end])
        previous = identity(page["source"], page["key"])
        pages.append((previous, page))

    cut = identity("discovery-cuts", key)
    # Look up the preceding page too for the poll that completes a page.
    probes = [cut, *(ref for ref, _ in pages[-2:])]
    found = _existing(group.history, probes) if group.history is not None else {}
    if found.get(cut, {}).get("version") == 1:
        # The existing occurrence (including any export receipt) must
        # survive an upgrade byte for byte. Recheck the original rows too.
        return group.add("discovery-cuts", key, "DiscoveryObserved", meta, *order)

    reused = 0
    for ref, page in reversed(pages[-2:]):
        if _match(found.get(ref), page):
            reused = page["data"]["count"]
            break
    receipts = group.rows[start:]
    del group.rows[start:]
    for _, page in pages[reused // PAGE:]:
        end = page["data"]["count"]
        group.rows.extend(receipts[end - PAGE:end])
        group.rows.append(page)
    tail = len(pages) * PAGE
    group.rows.extend(receipts[tail:])
    inputs = [previous, *order[tail:]]
    group.rows.append(event("discovery-cuts", key, "DiscoveryObserved", meta, inputs=inputs, version=2))
    return cut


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
    local = factory_launch.destination(".")
    invoked = os.environ.get("ITL_EVENT_INVOCATION")
    group = Group(local)
    cut = snapshot(group, events)
    if invoked:
        group.history = factory_launch.guarded(local, invoked)
        group.add("discovery-commands", digest([invoked, command, cut]), "DiscoveryChecked",
                  dict(command=command), invoked, cut)
    try:
        group.flush_scan(closing=2 if invoked else 1)
    except factory_launch.LaunchUnavailable:
        group.history = local
        group.rows[-1] = factory_launch.gap(cut)
        group.flush_scan(closing=2)
        factory_launch.warn()


def _ordered(cuts, by_id):
    """Expand the longest paged cut once. Other cuts must name its prefixes."""
    for row in cuts:
        n = row["data"]["count"]
        if (type(n) is not int or n < 1 or n > len(by_id) or row["version"] not in (1, 2)
                or row["version"] == 1 and len(row["inputs"]) != n
                or row["version"] == 2 and (n < PAGE or len(row["inputs"]) != 1 + n % PAGE)):
            raise ValueError("invalid discovery cut")
    selected = max(cuts, key=lambda r: r["data"]["count"])
    enrollment = selected["data"]["enrollment"]

    def independent():
        return ValueError("independent discovery histories, select --cut from " + ", ".join(r["id"] for r in cuts))

    if any(r["data"]["enrollment"] != enrollment for r in cuts):
        raise independent()
    paged = max((r for r in cuts if r["version"] == 2), key=lambda r: r["data"]["count"], default=None)
    pages = {}
    if paged:
        ref = paged["inputs"][0]
        end = paged["data"]["count"] // PAGE * PAGE
        while end:
            page = by_id.get(ref)
            if not page or len(page["inputs"]) != PAGE + (end > PAGE):
                raise ValueError("missing discovery page")
            previous = page["inputs"][0] if end > PAGE else None
            refs = page["inputs"][-PAGE:]
            if selected["version"] == 1 and refs != selected["inputs"][end - PAGE:end]:
                raise independent()
            expected = _page(previous, enrollment, end, [by_id[i] for i in refs])
            if not _match(page, expected):
                raise ValueError("mismatched discovery page")
            pages[end] = ref
            ref, end = previous, end - PAGE
    if selected["version"] == 1:
        order = selected["inputs"]
    else:
        order = [ref for page in reversed(pages.values()) for ref in by_id[page]["inputs"][-PAGE:]]
        order.extend(selected["inputs"][1:])
    if len(set(order)) != len(order) or digest(order) != selected["key"]:
        raise ValueError("invalid discovery cut")
    for row in cuts:
        n = row["data"]["count"]
        end = n // PAGE * PAGE
        expected = order[:n] if row["version"] == 1 else [pages[end], *order[end:n]]
        if n > len(order) or row["inputs"] != expected:
            raise independent()
    return selected, order


def roster_events(ident):
    # Keep every native control kind for each enrollment of this repository.
    # A cut selects a source order. Handoffs can arrive after that cut.
    source = "discovery/" + discovery.key(ident)
    return dict(sources=(source, "discovery-cuts", "discovery-pages", "intake", "merge-intake", "rounds"),
                source_prefixes=source + "/")


def status(rows, ident, start, end, at, cut=None):
    """Only comparable prefixes have a latest status. Backfills cannot rewind the cursor."""
    repo = discovery.key(ident)
    cuts = [r for r in rows if r["source"] == "discovery-cuts" and r["kind"] == "DiscoveryObserved"
            and r["data"]["repository"] == repo and (cut is None or cut == r["id"])]
    if not cuts:
        raise ValueError("no matching discovery cut for this repository")
    by_id = {r["id"]: r for r in rows}
    selected, order = _ordered(cuts, by_id)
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
    repository = discovery.key(doc["enrollment"]["numericId"])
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
            if data["enrollment"] != doc["enrollmentReceipt"] or data["subscription"] != repository:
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
