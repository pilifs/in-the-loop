"""Import bounded writer scans and rebuild consumer progress without a writer."""
from collections import defaultdict
from dataclasses import dataclass
from itertools import chain, pairwise
import json
import os
from pathlib import Path

from factory_events import Group, checked_link, digest, event, fields, identity, key
import factory_launch
from viewer_invalidations import coalesce_ledger_events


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
_ATTEMPT = ("attempt", "submission", "before", "candidate", "tree")
JUDGMENTS = ("ClaimReviewed", "PairedClaimReviewed", "ClaimReassessed")


def _observe(group, seq, p, inputs):
    kind = p["kind"]
    data = fields(p, _COMMON + " " + _BY_KIND.get(kind, ""))
    # Opaque source records may include private dictionaries even in
    # otherwise short fields. Keep only known structured references.
    data = {name: value for name, value in data.items()
            if isinstance(value, (str, int)) or name in ("files", "receipts", "selected")}
    if kind == "CommitLanded":
        data["paths"] = (p.get("evidence") or {}).get("changedPaths") or p.get("paths", [])
    if isinstance(p.get("payload"), dict):
        data["payload"] = fields(p["payload"], "run phase entry leg source digest registration receipts")
    return group.add("writer/" + p["repository"], p["id"], kind, dict(seq=seq, payload=data), *inputs, at=p.get("at"))


def record_submission(root, seq, recorded):
    """Observe a new attempt only after the writer has released its locks."""
    group = Group(factory_launch.destination(root))
    _observe(group, seq, recorded, [])
    return factory_launch.observe(group.history, group.rows, invocation=os.environ.get("ITL_EVENT_INVOCATION"))


def _collector(row):
    data = row["data"]
    return (row["kind"] == "JobCollected" and row["source"].startswith("collector/")
            and row["source"][10:] == data.get("job") and row["key"] == data.get("receiptSha256"))


def _judgments(rows):
    reviews = defaultdict(list)
    for row in rows:
        if row["version"] == 1 and row["source"].startswith("java/") and row["kind"] in JUDGMENTS:
            reviews["review/" + row["source"][5:], row["data"]["reviewSha256"]].append(row["id"])
    return reviews


def _edition(view):
    p = view["data"]["payload"]
    if not p.get("aggregate", "").startswith("review/"):
        return None
    if view["source"] != "writer/" + p["repository"]:
        raise ValueError("different review repository")
    if not all(isinstance(p.get(k, ""), str) for k in ("revision", "submission")):
        raise ValueError("invalid review reference")
    case = p["aggregate"][7:]
    pin = p.get("files", {}).get("review.json")
    if not pin:
        # Legacy submissions can show the review, but no matching evidence.
        return dict(case=case, event=view["id"])
    if not isinstance(pin, str):
        raise ValueError("invalid review edition")
    inputs = []
    # Earlier demonstrations listed job names alone. They identify
    # no particular edition of a collector receipt.
    if isinstance(p.get("receipts"), dict):
        for job, item in sorted(p["receipts"].items()):
            if not isinstance(item, dict) or not item.get("receipt") or not item.get("source"):
                continue
            receipt, source = item["receipt"], item["source"]
            if not isinstance(receipt, str) or not isinstance(source, str):
                raise ValueError("invalid review receipt")
            inputs.append(dict(job=job, receipt=receipt, sourceCommit=source))
    return dict(event=view["id"], case=case, reviewSha256=pin,
                **fields(p, "repository revision submission generation"), receipts=inputs)


def review_editions(rows, *, on_gap=None, include_unpinned=False, judgments=None):
    """Read the writer's accepted output and selected input pins independently.

    A backfill can supply either after the writer scan. These matches at the
    selected cutoff never change the original inputs of a ViewPublished event.
    """
    editions = {}
    for row in rows:
        if row["version"] != 1 or not row["source"].startswith("writer/") or row["kind"] != "ViewPublished":
            continue
        view = checked_link(row, _edition, on_gap=on_gap)
        if view and (include_unpinned or "reviewSha256" in view):
            editions[row["id"]] = view
    pinned = {("java/" + d["case"], d["reviewSha256"]) for d in editions.values() if "reviewSha256" in d}
    if not pinned:
        return editions
    if judgments is None:
        # A submission can be read without checking every other plan or
        # loading the round index. Only count evidence for these editions.
        from job_evidence import Evidence
        by_id = {r["id"]: r for r in rows if r["version"] == 1}
        only = set()
        for r in by_id.values():
            if r["kind"] not in JUDGMENTS or not r["source"].startswith("java/"):
                continue
            review, plan = r["data"].get("reviewSha256"), r["data"].get("planSha256")
            if not isinstance(review, str) or not isinstance(plan, str):
                if on_gap is None:
                    raise ValueError("invalid review or plan reference")
                on_gap(r)
            elif (r["source"], review) in pinned:
                only.add((r["source"], plan))
        judgments = Evidence(by_id, only=only, on_gap=on_gap).judgments
    reviews = _judgments(r for r in rows if r["id"] in judgments)
    results = {(r["data"]["job"], r["key"], r["data"]["sourceCommit"]): r["id"]
               for r in rows if r["version"] == 1 and _collector(r) and r["data"].get("sourceCommit")}
    for edition in editions.values():
        if "reviewSha256" not in edition:
            continue
        for item in edition["receipts"]:
            item["result"] = results.get((item["job"], item["receipt"], item["sourceCommit"]))
        edition["judgments"] = reviews.get(("review/" + edition["case"], edition["reviewSha256"]), [])
    return editions


def read_evidence_links(history, records, deliveries):
    rows = history.read(source_prefixes=("collector/", "java/", "writer/"))
    return evidence_links(rows, records, deliveries)


def evidence_links(rows, records, deliveries=()):
    """Choose earlier evidence by the exact version the writer observed.

    A second import preserves the inputs of the original observation. Later
    discoveries cannot retroactively become inputs to an earlier event.
    """
    receipts, reviews, prior = {}, _judgments(rows), {}
    plans = defaultdict(list)
    # A completed notify delivery identifies the receipt bytes the writer
    # read from the accepted tree. These are independent of declared inputs.
    notified = {d["event"]: d["detail"] for d in deliveries
                if d["consumer"] == "notify" and d["state"] == "done"
                and d.get("kind") == "CommitLanded" and isinstance(d.get("detail"), dict)}
    # Only a successful intake acknowledgment identifies the selected command.
    # A later coverage receipt does not mean that this event prompted a review.
    intake = {d["event"]: d["detail"] for d in deliveries
              if d["consumer"] == "review-intake" and d["state"] == "done"
              and isinstance(d.get("detail"), dict) and d["detail"].get("reviewCommand")
              and d["detail"].get("state") != "covered"}
    selections = defaultdict(list)
    for row in rows:
        source, kind, data = row["source"], row["kind"], row["data"]
        if row["version"] != 1:
            continue
        if _collector(row):
            receipts[data["job"], row["key"]] = row["id"]
        elif kind == "PlanRecorded" and source.startswith("java/") and source[5:] == data.get("case"):
            plans["review/" + data["case"], data["planSha256"]].append(row["id"])
        elif source.startswith("writer/"):
            prior[source, row["key"]] = row["inputs"]
    links = {}
    for record in records:
        p = record["payload"]
        ident = p["id"]
        key = ("writer/" + p["repository"], ident)
        if p["kind"] == "ReviewEvidenceAvailable" and ident in intake:
            detail = intake[ident]
            selections[p["repository"], detail["reviewCommand"]].append((p, detail))
        if key in prior:
            links[ident] = prior[key]
        elif p["kind"] == "CommitLanded" and ident in notified:
            detail = notified[ident]
            if (p.get("state") == "accepted" and p.get("candidate")
                    and detail.get("revision") == p["candidate"] == p.get("after")
                    and isinstance(detail.get("jobReceipts"), dict)):
                refs = [receipts[job, pin] for job, pin in sorted(detail["jobReceipts"].items())
                        if isinstance(pin, str) and (job, pin) in receipts]
                if refs:
                    links[ident] = refs
        elif p["kind"] in ("JobReceiptObserved", "ReviewEvidenceAvailable"):
            if ref := receipts.get((p.get("job"), p.get("receipt"))):
                links[ident] = [ref]
        elif p["kind"] == "PrepareReview" and p.get("command") and isinstance(p.get("payload"), dict):
            selection = p["payload"]
            matched = plans.get((p["aggregate"], selection.get("plan")), [])
            refs = matched.copy() if len(matched) == 1 else []
            for evidence, detail in selections[p["repository"], p["command"]]:
                if (evidence["aggregate"] == p["aggregate"] == "review/" + evidence["case"]
                        and detail.get("source") and detail["source"] == selection.get("source")
                        and detail.get("generation") and detail["generation"] == p.get("generation")
                        and (not evidence.get("job") or evidence["job"] in (selection.get("receipts") or []))):
                    refs.append(identity(key[0], evidence["id"]))
            if refs:
                links[ident] = refs
        elif p["kind"] == "ViewPublished" and p["aggregate"].startswith("review/"):
            pin = p.get("files", {}).get("review.json")
            if refs := reviews.get((p["aggregate"], pin)):
                links[ident] = refs
    return links


def _attempt(p):
    return tuple(p[field] for field in _ATTEMPT)


def snapshot(group, records, deliveries, *, links=None, live=False):
    """One complete scan in native sequence order, then a delivery state observation.

    links binds source IDs to earlier ITL inputs explicitly supplied by the caller.
    A receipt digest and a command ID are never treated as writer event IDs.
    Finish a historical import with flush_scan(group). Only live=True
    commits immediately and can dispatch on a new delivery observation.
    """
    seen = observe_records(group, records, links)
    rows = [fields(d, "event kind consumer state tries") for d in deliveries]
    if len({(d["consumer"], d["event"]) for d in rows}) != len(rows):
        raise ValueError("duplicate delivery")
    if any(d["event"] not in seen for d in rows):
        raise ValueError("delivery outside supplied scan")
    cut = _cut(group, records[0]["payload"]["repository"], records[-1]["seq"], records[-1]["id"], rows, seen)
    if live:
        flush_scan(group)
        return group.history.emit(cut)
    group.rows.append(cut)
    return identity(cut["source"], cut["key"])


def observe_records(group, records, links=None):
    """A source-ordered scan or one complete launch chain. Only snapshot records progress."""
    if not records:
        raise ValueError("expected an ordered writer scan")
    repository = records[0]["payload"]["repository"]
    seen, commands, attempts, commits = {}, {}, {}, {}
    projections, legs, accepted = {}, {}, {}
    last = 0
    for row in records:
        p = row["payload"]
        seq, ident, kind = row["seq"], row["id"], row["kind"]
        if (type(seq) is not int or seq <= last or ident in seen or p["id"] != ident
                or p["kind"] != kind or p["repository"] != repository):
            raise ValueError("unexpected writer event identity or sequence")
        last = seq
        inputs = list((links or {}).get(ident, ()))
        if kind in ("SubmissionSatisfied", "CommitLanded"):
            inputs.append(attempts.get(_attempt(p)))
        elif kind == "ProjectionRequested":
            inputs.append(seen.get(p.get("cause")))
        elif kind == "ViewPublished" and p.get("submission") and p.get("aggregate", "").startswith("review/"):
            # A satisfied review receipt names a revision already on the
            # line. Its own submission produced no new landing.
            # Preserve the original link on older revision-only imports.
            if commits.get(p["revision"]) not in inputs:
                inputs.append(accepted.get((p["submission"], p["revision"])))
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
        handle = _observe(group, seq, p, inputs)
        seen[ident] = handle
        if kind == "SubmissionRecorded":
            attempts[_attempt(p)] = handle
        if kind in ("CommitLanded", "SubmissionSatisfied"):
            accepted[p["submission"], p["after"]] = handle
        if kind == "CommitLanded":
            commits[p["after"]] = handle
        if kind in ("LaunchAgentLeg", "AgentLegStarted"):
            legs[p["cause"]] = handle
        if kind == "DisclosureProjected":
            projections[p["generation"]] = handle
        if p.get("command"):
            commands[p["command"]] = handle
    return seen


def flush_scan(group):
    """Import a validated scan in journal order. Only the last row can advance progress."""
    return group.flush_scan() if group.rows else []


def _cut(group, repository, through, last, deliveries, seen):
    """Keep existing single-payload observations stable, including at the size boundary."""
    source = "writer/" + repository
    position = key(repository, through, last, deliveries)
    data = dict(source=source, through=through, deliveries=deliveries)
    inline = event("writer-progress", position, "DeliveriesObserved", data, inputs=seen.values())
    # A v1 entry includes a 13-digit millisecond timestamp. All the
    # fields here are strings and integers. Count compact UTF-8, not escapes
    # added by the Python client on the way to the CLI.
    entry = [dict(recorded_ms=10**12, event=inline)]
    if len(json.dumps(entry, ensure_ascii=False, separators=(",", ":")).encode()) <= 1024 * 1024:
        return inline
    by_event = defaultdict(list)
    for delivery in deliveries:
        by_event[delivery["event"]].append(delivery)
    pages = []
    ids = list(seen)
    for start in range(0, len(ids), 256):
        chunk = ids[start:start + 256]
        refs = [seen[i] for i in chunk]
        rows = [d for i in chunk for d in by_event[i]]
        page = dict(source=source, deliveries=rows)
        pages.append(group.add("writer-progress", key("page", refs, page), "DeliveryPage", page, *refs))
    data = dict(source=source, through=through, events=len(seen), deliveryCount=len(deliveries))
    return event("writer-progress", key("pages", data, pages), "DeliveriesObserved", data, inputs=pages, version=2)


def submissions(rows, *, on_gap=None):
    """One entry per attempt. A request alone says nothing about admission."""
    attempts, accepted = {}, {}
    publications, late = [], {}
    editions = review_editions(rows, on_gap=on_gap, include_unpinned=True)
    receipts = {r["id"]: dict(job=r["data"]["job"], receipt=r["key"], event=r["id"])
                for r in rows if r["version"] == 1 and _collector(r)}
    landed = {}
    for row in rows:
        if row["version"] != 1:
            continue
        source, kind, data = row["source"], row["kind"], row["data"]
        if source.startswith("writer-review/") and kind == "AcceptedReviewChecked" and data.get("landing"):
            if row["inputs"] and row["inputs"][-1] == data["landing"]:
                late[row["inputs"][0]] = row
        if not source.startswith("writer/") or kind not in (
                "SubmissionRecorded", "CommitLanded", "SubmissionSatisfied", "JobReceiptObserved", "ViewPublished"):
            continue
        if kind == "ViewPublished":
            # Never fall back to an unpinned link for a rejected edition.
            if review := editions.get(row["id"]):
                publications.append((row, review))
            continue
        p = data["payload"]
        if source != "writer/" + p["repository"]:
            raise ValueError("different submission repository")
        if kind == "JobReceiptObserved":
            # Notify may have finished after the landing was imported. Keep
            # that earlier event intact and follow the later observation.
            result = landed.get((source, p.get("revision")))
            if result and result["event"] in row["inputs"] and p.get("job") and p.get("receipt"):
                ref = identity("collector/" + p["job"], p["receipt"])
                observed = p.get("aggregate") == "job/" + p["job"] and p.get("cause") == p["receipt"]
                if ref in receipts and (ref in row["inputs"] or observed):
                    result["receipts"][ref] = receipts[ref]
            continue
        target = attempts.setdefault((source, _attempt(p)), dict(
            repository=p["repository"], **{k: p[k] for k in _ATTEMPT},
            request=None, inputs=[], result=None))
        if kind == "SubmissionRecorded":
            target.update(request=row["id"], inputs=row["inputs"])
        else:
            result = dict(event=row["id"], kind=kind, revision=p["after"], reviews=[],
                          receipts={})
            if kind == "CommitLanded":
                result["receipts"].update((i, receipts[i]) for i in row["inputs"] if i in receipts)
                landed[source, p["after"]] = result
            target["result"] = result
            accepted[source, p["submission"], p["after"]] = result
    for row, review in publications:
        p = row["data"]["payload"]
        result = accepted.get((row["source"], p.get("submission"), p.get("revision")))
        marker = late.get(row["id"])
        if result and (result["event"] in row["inputs"] or
                       (marker and marker["source"] == "writer-review/" + p["repository"]
                        and marker["key"] == row["key"] and marker["data"]["landing"] == result["event"]
                        and marker["data"].get("revision") == p.get("revision")
                        and marker["data"].get("reviewSha256") == review.get("reviewSha256"))):
            result["reviews"].append(review)
    for attempt in attempts.values():
        if result := attempt["result"]:
            result["receipts"] = list(result["receipts"].values())
    return list(attempts.values())


def describe_submissions(attempts):
    for attempt in attempts:
        print(attempt["submission"], "· attempt", attempt["attempt"])
        print("  candidate", attempt["candidate"], "· request", attempt["request"] or "unobserved")
        if attempt["inputs"]:
            print("  request inputs", *attempt["inputs"])
        result = attempt["result"]
        if not result:
            print("  no recorded disposition")
            continue
        print(" ", result["kind"], result["revision"], "·", result["event"])
        for receipt in result["receipts"]:
            print("    receipt", receipt["job"], "·", receipt["event"])
        for review in result["reviews"]:
            print("    accepted review", review["case"], "·", review["event"])
            for pin in review.get("receipts", []):
                print("      selected", pin["job"], "→", pin["result"] or "no matching receipt")
            if "judgments" in review:
                print("     ", len(review["judgments"]), "recorded judgments for", review["reviewSha256"][:12])


def _is_cut(row):
    return row["source"] == "writer-progress" and row["kind"] == "DeliveriesObserved"


@dataclass(frozen=True)
class _Page:
    inputs: list
    deliveries: list
    first: int
    last: int
    done: int


class _Coverage:
    """Check each referenced page once within a single writer replay."""

    def __init__(self):
        self.by_id = {}
        self.pages = {}
        # The ledger inserts deliveries and never reopens done work.
        self.events, self.tasks, self.settled = set(), set(), set()

    def check(self, row, source):
        refs, deliveries = row["inputs"], row["data"]["deliveries"]
        native = set()
        first = last = 0
        for ref in refs:
            fact = self.by_id.get(ref)
            if not fact or fact["source"] != source or fact["version"] != 1:
                raise ValueError("unsupported or incomplete writer scan")
            seq = fact["data"]["seq"]
            if type(seq) is not int or seq <= last:
                raise ValueError("unordered writer events in delivery page")
            first = first or seq
            last = seq
            native.add(fact["key"])
        if not refs or any(d["event"] not in native for d in deliveries):
            raise ValueError("missing writer events or delivery outside its page")
        tasks = {(d["event"], d["consumer"]) for d in deliveries}
        done = {(d["event"], d["consumer"]) for d in deliveries if d["state"] == "done"}
        if len(tasks) != len(deliveries):
            raise ValueError("duplicate delivery in writer snapshot")
        self.events.update(refs)
        self.tasks.update(tasks)
        self.settled.update(done)
        return _Page(refs, deliveries, first, last, len(done))

    def page(self, ref, source):
        if ref not in self.pages:
            page = self.by_id.get(ref)
            if (not page or page["source"] != "writer-progress" or page["kind"] != "DeliveryPage"
                    or page["version"] != 1 or page["data"]["source"] != source
                    or key("page", page["inputs"], page["data"]) != page["key"]):
                raise ValueError("missing or mismatched writer delivery page")
            self.pages[ref] = self.check(page, source)
        return self.pages[ref]

    def rank(self, row):
        cut, refs = row["data"], row["inputs"]
        source = cut["source"]
        if not source.startswith("writer/"):
            raise ValueError("invalid writer scan source")
        if row["version"] == 1:
            pages = [self.check(row, source)]
        elif row["version"] == 2 and key("pages", cut, refs) == row["key"]:
            pages = [self.page(ref, source) for ref in refs]
            if any(left.last >= right.first for left, right in pairwise(pages)):
                raise ValueError("overlapping or unordered writer delivery pages")
        else:
            raise ValueError("unsupported or incomplete writer scan")
        if not pages or type(cut["through"]) is not int or pages[-1].last != cut["through"]:
            raise ValueError("writer cutoff does not match included events")
        # Each delivery belongs to a single event within disjoint native
        # sequence ranges, so these sums count distinct events and tasks.
        events = sum(len(p.inputs) for p in pages)
        tasks = sum(len(p.deliveries) for p in pages)
        if row["version"] == 2 and (type(cut["events"]) is not int or type(cut["deliveryCount"]) is not int
                                    or events != cut["events"] or tasks != cut["deliveryCount"]):
            raise ValueError("incomplete writer scan")
        return (cut["through"], events, tasks, sum(p.done for p in pages)), pages


def _scan(rows, selected):
    """Select one whole scan in a single traversal of journal order."""
    coverage = _Coverage()
    sources = set()
    best, rank = None, ()
    for row in rows:
        if not _is_cut(row):
            if row["source"].startswith("writer/") or row["source"] == "writer-progress":
                coverage.by_id[row["id"]] = row
            continue
        if selected is not None and row["id"] != selected:
            continue
        sources.add(row["data"]["source"])
        if len(sources) > 1:
            continue
        position, pages = coverage.rank(row)
        # Arrival order breaks ties for transient states only.
        if position >= rank:
            best, rank = pages, position
    if len(sources) > 1:
        raise ValueError("select one recorded writer with --cut ID")
    if best is None:
        if selected is not None:
            raise ValueError("expected a recorded DeliveriesObserved event ID")
        raise ValueError("no recorded writer delivery snapshot at this revision")

    # The winner is a subset of each union by construction. Equal counts
    # imply complete coverage, even if two scans had equally sized sets.
    if rank[1:] != (len(coverage.events), len(coverage.tasks), len(coverage.settled)):
        raise ValueError("incompatible writer snapshots, select --cut ID")
    scans = []
    for page in best:
        for ref in page.inputs:
            fact = coverage.by_id[ref]
            scans.append(dict(id=fact["key"], kind=fact["kind"], **fact["data"]))
    return rank[0], scans, chain.from_iterable(p.deliveries for p in best)


def _bounded_rows(history, offline, at, cut, trigger):
    stop = trigger if trigger is not None else cut
    reached = None
    for page in history.pages(offline=offline, at=at, sources="writer-progress", source_prefixes="writer/"):
        # A live trigger still considers earlier settlements. Drain the
        # remaining pages for the stream integrity and exit checks.
        if reached is not None:
            continue
        for row in page["events"]:
            yield row
            if row["id"] == stop:
                reached = row
                break
    if reached is not None and not _is_cut(reached):
        raise ValueError("expected a recorded DeliveriesObserved event ID")
    if stop is not None and reached is None:
        raise ValueError("missing writer refresh trigger" if trigger is not None
                         else "unknown event or observation, expected a recorded DeliveriesObserved event ID")


def read_progress(history, consumer=None, *, offline=None, at=None, cut=None, trigger=None):
    """Rebuild from writer records alone. Publish nothing on a partial read."""
    if cut is not None and trigger is not None:
        raise ValueError("choose a writer scan or a live trigger")
    rows = _bounded_rows(history, offline, at, cut, trigger)
    try:
        return progress(rows, consumer, cut=cut)
    except (KeyError, TypeError, AttributeError, ValueError) as exc:
        # Even a bad projection must not hide a failed journal read.
        for _ in rows:
            pass
        if isinstance(exc, ValueError):
            raise
        raise ValueError("malformed writer scan") from exc


def progress(rows, consumer=None, *, cut=None):
    """Same consumer contract as Ledger.consumer_progress on one immutable cut."""
    through, scans, observed = _scan(rows, cut)
    order = {r["id"]: r["seq"] for r in scans}
    deliveries = sorted((d for d in observed if not consumer or consumer == d["consumer"]),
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
    return dict(consumers=consumers, deliveries=deliveries, through=through,
                invalidations=coalesce_ledger_events(scans))


def disclosure(group, guard, selected_input=None):
    """Keep the precise decision version private. Only a delivery binds released bytes."""
    from factory.landing.commit_writer import key as writer_key
    repository = guard.authority.baseline()["repository"]
    states, links = {}, {}
    # A finding subject can have several editions. Only the confirmation
    # revision selected at assessment identifies the right proposal.
    findings, prior = {}, {}
    for row in chain(group.history.read(sources=("findings", "disclosure")), group.rows):
        if row["version"] != 1:
            continue
        if row["source"] == "findings" and row["kind"] == "FindingAssessed":
            findings[row["key"]] = identity("findings", row["key"])
        elif row["source"] == "disclosure" and row["kind"] == "DisclosureDecision":
            prior[row["key"]] = row["inputs"]
    history = {row["generation"]: row for row in guard.history()}
    with guard.authority.ledger() as ledger:
        # Take one read transaction. Selection and receipt can otherwise
        # straddle a change to the guard's generation.
        ledger.db.execute("BEGIN")
        policy = guard.state(ledger)
        selections, checkpoints = {}, {}
        for fact in ledger.lookup():
            kind = fact["kind"]
            if kind not in ("DisclosureChanged", "DisclosureProjected", "DisclosureDelivered"):
                continue
            generation = fact["generation"]
            if fact["repository"] != repository:
                raise ValueError("unexpected disclosure repository")
            if kind == "DisclosureChanged":
                record = history.get(generation)
                if not record or writer_key(record) != fact["cause"]:
                    raise ValueError("disclosure history differs from writer observation")
                if record["action"] == "checkpoint":
                    checkpoints[generation] = fact["id"]
                decision = record.get("decision")
                if not decision:  # Pauses and concerns can precede a specific assessment.
                    continue
                unit = record["unit"]
                if unit != decision["unit"]:
                    raise ValueError("different disclosure unit")
                data = fields(decision, "policy pin producer inputs state")
                data.update(unit=unit, generation=generation, action=record["action"],
                            manifest=writer_key(decision["outputs"]))
                position = key(repository, generation)
                confirmations = [findings.get(pin) for name, pin in sorted(decision["inputs"].items())
                                 if name.startswith("confirmation/")]
                inputs = prior.get(position, confirmations or [(selected_input or {}).get(unit)])
                ref = group.add("disclosure", position, "DisclosureDecision", data, *inputs, at=record["at"])
                states[unit] = decision, ref
                links[fact["id"]] = [ref]
            elif kind == "DisclosureProjected":
                selections[generation] = fact
            else:
                links[fact["id"]] = _delivery(group, ledger, fact, policy, selections, checkpoints, states)
    return links


def _delivery(group, ledger, fact, policy, selections, checkpoints, states):
    """Bind an acknowledged delivery to the exact signed selection."""
    from factory.landing.commit_writer import key as writer_key
    from publication_guard.vault import verify
    generation = fact["generation"]
    ident = fact["receipt"]
    row = ledger.db.execute("SELECT body FROM disclosure_receipts WHERE id=?", (ident,)).fetchone()
    if not row:
        raise ValueError("missing delivery receipt")
    receipt = json.loads(row[0])
    body = receipt["body"]
    verify(policy["verifier"], body, receipt["signature"])
    if (writer_key(body) != ident or fact["cause"] != ident or body["generation"] != generation
            or body["schema"] != "itl-release/1" or body["policy"] != policy["policy"]):
        raise ValueError("unexpected delivery receipt")
    # The guard starts with an empty selection at its public
    # boundary. A checkpoint carries the immediately preceding
    # projection forward without another render (gates._advance).
    data = fields(body, "destination policy outputs generation commit dependencies")
    extra = []
    projection = selections.get(generation)
    if not projection and generation == 1:
        projection = dict(public=policy["baseline"], selected=[])
        data["basis"] = "baseline"
    elif not projection and generation in checkpoints and generation - 1 in selections:
        projection = selections[generation - 1]
        data["basis"] = "checkpoint"
        extra = [identity("writer/" + fact["repository"], i)
                 for i in (projection["id"], checkpoints[generation])]
    if (not projection or projection["public"] != body["commit"]
            or writer_key(projection["selected"]) != body["dependencies"]):
        raise ValueError("delivery lacks its exact disclosure selection")
    support = []
    for unit in projection["selected"]:
        decision, ref = states[unit]
        if decision["state"] != "clear":
            raise ValueError("selection lacks a clear decision")
        if any(body["outputs"].get(p) == pin for p, pin in decision["outputs"].items()):
            support.append(ref)
    delivery = group.add("destination", ident, "EvidenceDelivered", data, *support, at=receipt["deliveredAt"])
    return [delivery, *extra]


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


def pending_counts(rendered, receipt):
    """Check the delivered edition before counting its outstanding work."""
    if digest(rendered) != receipt["sha256"]:
        raise ValueError("progress file differs from the completed refresh")
    view = json.loads(rendered)
    if view["through"] != receipt["through"]:
        raise ValueError("progress cutoff differs from the completed refresh")
    return dict(through=view["through"], pending={
        c["consumer"]: c["outstanding"] for c in view["consumers"] if c["outstanding"]})


def refresh(history, destination, *, backlog=False):
    """Install a private projection and optionally summarize the delivered file."""
    path = Path(destination)

    def update(row, request):
        view = read_progress(history, trigger=identity(row["source"], row["key"]))
        raw = json.dumps(view, sort_keys=True).encode()
        temporary = path.with_suffix("." + request)
        # Only an exclusive create gives this refresh a file it can remove.
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            # Keep one owner even if stream construction or closing fails.
            try:
                with os.fdopen(fd, "wb", closefd=False) as f:
                    f.write(raw)
            finally:
                os.close(fd)
            temporary.replace(path)
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
        return dict(through=view["through"], sha256=digest(raw))

    def summarize(row, request):
        return pending_counts(path.read_bytes(), row["data"])

    for version in (1, 2):
        step = history.subscribe("writer-progress", "DeliveriesObserved", "consumer-progress", update, version=version)
        if backlog:
            step.then("consumer-backlog", summarize)


# Keep all kinds in these sources. A referenced ID occupied by the
# wrong decision or receipt must still fail the release checks.
RELEASE_EVENTS = dict(sources=("disclosure", "findings", "destination"), source_prefixes="writer/")


def releases(rows):
    """Read recorded selections and receipts. Never reopen the guard or a destination."""
    decisions, selections, changes, facts = {}, {}, {}, {}
    report = []
    for row in rows:
        if row["version"] != 1:
            continue
        source, kind, ident = row["source"], row["kind"], row["id"]
        facts[ident] = row
        if not source.startswith("writer/") or kind not in (
                "DisclosureChanged", "DisclosureProjected", "DisclosureDelivered"):
            continue
        p = row["data"]["payload"]
        repo, generation = p["repository"], p["generation"]
        if source != "writer/" + repo:
            raise ValueError("unexpected disclosure repository")
        item = dict(repository=repo, generation=generation, event=ident, kind=kind)
        report.append(item)
        if kind == "DisclosureChanged":
            changes[repo, generation] = ident
            ref = identity("disclosure", key(repo, generation))
            decision = facts.get(ref)
            if not decision or ref not in row["inputs"]:
                continue
            d = decision["data"]
            if decision["kind"] != "DisclosureDecision" or d["generation"] != generation:
                raise ValueError("different decision generation")
            decisions[repo, d["unit"]] = ref
            item.update(decision=ref, **fields(d, "unit state action manifest pin"))
            pins = {pin for name, pin in d["inputs"].items() if name.startswith("confirmation/")}
            item["assessments"] = []
            for parent in decision["inputs"]:
                f = facts.get(parent)
                if not f or f["source"] != "findings" or f["kind"] != "FindingAssessed":
                    continue
                if pins and f["key"] not in pins:
                    raise ValueError("different finding confirmation")
                item["assessments"].append(dict(event=parent, basis="confirmation" if pins else "declared",
                                                **fields(f["data"], "action review withdrawn")))
        elif kind == "DisclosureProjected":
            # Freeze decision IDs here. Later changes to a unit cannot
            # reinterpret an older selection or its destination receipt.
            selected = {u: decisions.get((repo, u)) for u in p["selected"]}
            item.update(commit=p["public"], selected=selected)
            selections[repo, generation] = item
        else:
            ref = identity("destination", p["receipt"])
            item.update(receipt=p["receipt"])
            delivery = facts.get(ref)
            if not delivery or ref not in row["inputs"]:
                continue
            _match_delivery(item, row, delivery, selections, changes, facts)
    return report


def _match_delivery(item, row, delivery, selections, changes, facts):
    """Recheck the links and manifest from ITL alone."""
    from factory.landing.commit_writer import key as writer_key
    repo, generation, ref = item["repository"], item["generation"], delivery["id"]
    d = delivery["data"]
    basis = d.get("basis", "projection")
    if delivery["kind"] != "EvidenceDelivered" or d["generation"] != generation:
        raise ValueError("different destination generation")
    if basis == "baseline" and generation == 1:
        projection = dict(event=None, selected={}, commit=d["commit"])
    else:
        if basis == "checkpoint":
            item["checkpoint"] = changes.get((repo, generation))
            if item["checkpoint"] not in row["inputs"]:
                raise ValueError("missing checkpoint observation")
        elif basis != "projection":
            raise ValueError("unknown selection basis")
        origin = generation - 1 if basis == "checkpoint" else generation
        projection = selections.get((repo, origin))
        if not projection or projection["event"] not in row["inputs"]:
            raise ValueError("missing selection observation")
    if (d["commit"] != projection["commit"]
            or d["dependencies"] != writer_key(list(projection["selected"]))):
        raise ValueError("receipt and recorded selection disagree")
    manifest = writer_key(d["outputs"])
    exact = []
    for parent in delivery["inputs"]:
        decision = facts[parent]["data"]
        if (projection["selected"].get(decision["unit"]) != parent
                or decision["state"] != "clear" or decision["policy"] != d["policy"]):
            raise ValueError("delivery refers to an unselected decision")
        # A Git bundle, combined delivery or subset may have its own
        # manifest. It cannot attest the complete unit by itself.
        if decision["manifest"] == manifest:
            exact.append(parent)
    item.update(delivery=ref, destination=d["destination"], commit=d["commit"],
                selection=projection["event"], basis=basis, deliveredAt=delivery["occurred"],
                manifest=manifest, outputs=len(d["outputs"]), exactDecisions=exact)


def describe_releases(report):
    if not report:
        print("No disclosure history recorded.")
    for row in report:
        print(json.dumps(row["repository"]), "generation", row["generation"], row["event"])
        if row.get("decision"):
            print("  decision", row["decision"], "state", row["state"], "action", row["action"])
            for assessment in row["assessments"]:
                print("  finding assessment", assessment["event"], "via", assessment["basis"],
                      "proposed action", assessment["action"])
        elif row["kind"] == "DisclosureChanged":
            print("  policy change without a linked unit decision")
        elif row["kind"] == "DisclosureProjected":
            print("  selected", len(row["selected"]), "for commit", row["commit"])
            for unit, ref in row["selected"].items():
                print("  decision", ref or "unknown", "unit", unit)
        elif row.get("delivery"):
            noun = "output" if row["outputs"] == 1 else "outputs"
            print("  delivered", row["outputs"], noun, "to", json.dumps(row["destination"]), row["delivery"])
            print("  selection", row["selection"] or "initial public boundary", "receipt", row["receipt"])
            if row.get("checkpoint"):
                print("  carried forward at checkpoint", row["checkpoint"])
            print("  exact manifest match", " ".join(row["exactDecisions"]) or "none")
        else:
            print("  writer reports delivery, no linked destination detail", row["receipt"])
