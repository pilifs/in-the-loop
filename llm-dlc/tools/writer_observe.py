"""Observe the canonical writer index without reconciling, leasing or executing its work."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import subprocess
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from factory_events import Events, Group, fields, identity, key
from factory.base.problem import shown
from factory.landing.commit_writer import Authority, BASE, JOURNAL
import writer_events
from factory.landing import writer_ledger
import writer_details

COMMANDS = {"recorded", "preparing", "launching", "launch_unknown", "started", "completed", "cancelled"}
ATTEMPTS = {"recorded", "blocked", "stale", "superseded", "accepted", "satisfied"}
DELIVERIES = {"pending", "leased", "waiting", "blocked", "retry", "done"}
STATE = "writer-state/"
PAGE = 256
KINDS = {"CommandStateObserved": COMMANDS, "SubmissionStateObserved": ATTEMPTS,
         "DeliveryStateObserved": DELIVERIES}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def _records(ledger, repository):
    """Read pages using their actual final sequence, including across gaps."""
    records = []
    end = ledger.last_event()
    while end and (not records or records[-1]["seq"] < end["seq"]):
        after = records[-1]["seq"] if records else 0
        page = ledger.scan_events(after_seq=after)
        require(page and page[0]["seq"] > after, "incomplete writer scan")
        for row in page:
            p = row["payload"]
            require(p["repository"] == repository and row["kind"] == p["kind"] and row["id"] == p["id"]
                    and isinstance(row["kind"], str) and re.fullmatch("[A-Za-z][A-Za-z0-9]+", row["kind"])
                    and row["seq"] > after, "wrong writer record")
            after = row["seq"]
        records.extend(page)
    require(not end or records[-1] == end, "writer cutoff changed")
    return records


def _state(ledger, records, deliveries):
    """Match mutable indexes to actual source events, never to lease or reply text."""
    events = {r["id"]: r["kind"] for r in records}
    commands = {}
    attempts = {}
    for row in records:
        p = row["payload"]
        if "command" in p and "generation" in p and isinstance(p.get("payload"), dict):
            require(p["command"] not in commands, "duplicate writer command")
            commands[p["command"]] = p
        if p["kind"] == "SubmissionRecorded":
            require(p["attempt"] not in attempts, "duplicate submission attempt")
            attempts[p["attempt"]] = p

    selected = {r["aggregate"]: (r["command"], r["generation"])
                for r in ledger.db.execute("SELECT aggregate,command,generation FROM selections")}
    for r in ledger.db.execute("""SELECT id,kind,aggregate,generation,state,
            json_extract(answer,'$.state') AS outcome,
            json_extract(answer,'$.individualTransition') AS transition FROM commands ORDER BY id"""):
        p = commands.pop(r["id"])
        require(r["state"] in COMMANDS and all(r[k] == p[k] for k in ("kind", "aggregate", "generation")),
                "command differs from writer event")
        chosen = selected.get(r["aggregate"]) == (r["id"], r["generation"])
        if chosen:
            del selected[r["aggregate"]]
        data = dict(state=r["state"], selected=chosen, generation=r["generation"])
        if r["kind"] == "RequestCheckpoint" and r["outcome"] == "subsumed" and r["transition"] == "unconfirmed":
            data.update(outcome="subsumed", individualTransition="unconfirmed")
        yield p["id"], "CommandStateObserved", data
    require(not commands and not selected, "missing writer command or selected generation")

    for r in ledger.db.execute("SELECT id,submission,state FROM attempts ORDER BY id"):
        p = attempts.get(r["id"])
        require(p and p["submission"] == r["submission"] and r["state"] in ATTEMPTS, "unmatched submission state")
        yield p["id"], "SubmissionStateObserved", dict(state=r["state"])

    for d in deliveries:
        require(events.get(d["event"]) == d["kind"] and d["state"] in DELIVERIES
                and type(d["tries"]) is int and d["tries"] >= 0
                and re.fullmatch("[a-z][a-z0-9-]{0,63}", d["consumer"]), "invalid writer delivery")
        yield d["event"], "DeliveryStateObserved", fields(d, "state consumer tries")


def read_source(authority):
    base = authority.ref(BASE)
    require(base, "writer baseline unavailable")
    repo = authority.read(base)[0]["repository"]
    with writer_ledger.snapshot(authority) as ledger:
        records = _records(ledger, repo)
        deliveries = ledger.status()
        states = list(_state(ledger, records, deliveries))
        consumers = ledger.consumer_progress()
        cursor = ledger.cursor()
    require(base == authority.ref(BASE), "writer baseline changed")
    return repo, records, deliveries, states, consumers, cursor != authority.ref(JOURNAL)


def _check_columns(rows):
    """Never let a newly nested command or review field escape the v1 projection."""
    def pins(values):
        return isinstance(values, dict) and all(isinstance(v, str) for v in values.values())

    def receipt(item):
        return (isinstance(item, dict) and item.keys() <= {"source", "receipt", "outputs"}
                and isinstance(item.get("source"), str) and isinstance(item.get("receipt"), str)
                and pins(item.get("outputs", {})))

    for row in rows:
        if not row["source"].startswith("writer/"):
            continue
        data = row["data"]["payload"]
        for name in ("selected", "paths"):
            if name in data:
                require(isinstance(data[name], list) and all(isinstance(i, str) for i in data[name]),
                        "unexpected writer list")
        if "files" in data:
            require(pins(data["files"]), "unexpected writer manifest")
        if "receipts" in data:
            items = data["receipts"]
            require((isinstance(items, dict) and all(map(receipt, items.values())))
                    or (isinstance(items, list) and all(isinstance(i, str) for i in items)),
                    "unexpected writer receipts")
        for name, value in data.get("payload", {}).items():
            require(value is None or type(value) in (str, int) or (name == "receipts"
                    and isinstance(value, list) and all(isinstance(i, str) for i in value)),
                    "unexpected nested command payload")


def _equal(left, right):
    """Compare decoded JSON values without conflating booleans, integers or signed zeros."""
    kind = type(left)
    if kind is not type(right):
        return False
    if kind is dict:
        return len(left) == len(right) and _same(left, right)
    if kind is list:
        if len(left) != len(right):
            return False
        for x, y in zip(left, right):
            if not _equal(x, y):
                return False
        return True
    if kind is float:
        return repr(left) == repr(right)
    return left == right


def _same(expected, recorded):
    """Only the outer record may have extra journal metadata."""
    for field, value in expected.items():
        if field not in recorded or not _equal(value, recorded[field]):
            return False
    return True


def _index(rows):
    """Keep journal order for reverse lookups and one ID index for the verified head."""
    index = {row["id"]: row for row in rows}
    require(len(index) == len(rows), "duplicate writer observation")
    return index


def _delivery_cut(existing, progress, cut):
    # A delivery can go pending -> leased -> pending with the original
    # try count. Reusing its old cut alone would leave the leased state
    # last in the legacy progress reader. Record a distinct return to it.
    last = next((r for r in reversed(existing.values()) if writer_events._is_cut(r)
                 and r["data"]["source"] == progress["data"]["source"]), None)
    if not last or last["id"] == cut:
        return cut
    require(last["data"]["through"] <= progress["data"]["through"], "writer index moved backwards")
    if last["data"].get("revisit") == cut:
        progress.update(data=last["data"], key=last["key"])
        return last["id"]
    if cut in existing:
        data = dict(progress["data"], revisit=cut, previous=last["id"])
        label = "pages" if progress["version"] == 2 else "revisit"
        progress.update(data=data, key=key(label, data, progress["inputs"]))
        return identity(progress["source"], progress["key"])
    return cut


def _state_page_order(records, states, refs):
    """Keep a new command or submission from shifting every later page."""
    sequence = {row["id"]: row["seq"] for row in records}

    def order(item):
        (owner, kind, data), _ = item
        return sequence[owner], kind, data.get("consumer", "")

    return [ref for _, ref in sorted(zip(states, refs, strict=True), key=order)]


def _scan_pages(index, closing):
    """Check the previous scan before treating a mismatch as a different page layout."""
    data, refs, source = closing["data"], closing["inputs"], closing["source"]
    require(closing["key"] == key("state", data, refs) and closing["version"] == 1
            and type(data["entries"]) is int and data["entries"] >= 0, "invalid writer scan")
    count = (data["entries"] + PAGE - 1) // PAGE
    require(len(refs) in (1 + count, 2 + count), "wrong number of state pages")
    require(refs[0] in index, "incomplete prior writer projection")
    if len(refs) == 2 + count:
        prev = index.get(refs[-1])
        require(prev and prev["kind"] == "WriterScanCompleted" and prev["source"] == source, "wrong earlier scan")
    pages = []
    for ref in refs[1:1 + count]:
        page = index.get(ref)
        require(page and page["kind"] == "WriterStatePage" and page["source"] == source
                and page["version"] == 1, "incomplete prior writer projection")
        pages.append(page)
    return pages


def _prior_pages(pages, refs):
    """An unchanged legacy scan keeps its exact page IDs, even on upgrade."""
    return all(page["inputs"] == refs[i * PAGE:(i + 1) * PAGE] for i, page in enumerate(pages))


def _publish(history, existing, group, cut, source, states, pending, records):
    """Only the final pair announces completion. Identical state can return after an intervening change."""
    progress = group.rows.pop()
    writer_source = "writer/" + source[len(STATE):]
    writer_refs = {}
    pages, refs = [], []
    for owner, kind, data in states:
        ref = writer_refs.get(owner)
        if ref is None:
            ref = writer_refs[owner] = identity(writer_source, owner)
        refs.append(group.add(source, key(kind, ref, data), kind, data, ref))
    previous = next((row for row in reversed(existing.values()) if row["source"] == source
                     and row["kind"] == "WriterScanCompleted"), None)
    data = dict(through=progress["data"]["through"], journalPending=pending, entries=len(refs))
    prior = _scan_pages(existing, previous) if previous else []
    if not (previous and previous["data"] == data and previous["inputs"][0] == cut
            and _prior_pages(prior, refs)):
        refs = _state_page_order(records, states, refs)
    for start in range(0, len(refs), PAGE):
        chunk = refs[start:start + PAGE]
        pages.append(group.add(source, key("state-page", chunk), "WriterStatePage", {}, *chunk))
    inputs = [cut, *pages]
    if (previous and previous["data"] == data and previous["inputs"][:len(inputs)] == inputs
            and len(previous["inputs"]) in (len(inputs), len(inputs) + 1)):
        inputs = previous["inputs"]
    elif previous:
        # Reused pages are compared to their exact regenerated rows below.
        # Check any displaced page before extending the chain past it.
        reused = set(pages)
        for page in prior:
            if page["id"] not in reused:
                require(page["key"] == key("state-page", page["inputs"]), "wrong state page")
        inputs.append(previous["id"])
    group.rows.append(progress)
    completed = group.add(source, key("state", data, inputs), "WriterScanCompleted", data, *inputs)
    new = []
    for row in group.rows:
        ref = identity(row["source"], row["key"])
        if ref in existing:
            require(_same(row, existing[ref]), "writer history conflicts with this source")
        else:
            new.append(row)
    if not new:
        return completed, 0
    if completed in existing:
        # The scan attests to the cut and state pages. A newer extractor
        # can add details for earlier events without reopening that scan.
        detail = "writer-detail/" + source[len(STATE):]
        require(all(row["source"] == detail and row["kind"] == "WriterDetail" for row in new),
                "incomplete prior writer projection")
        return completed, len(history.append_batches(new))
    closing = 1 + int(cut not in existing)
    added = history.append_batches(new[:-closing], final=new[-closing:])
    return completed, len(added)


def _checked_state(index, source, completed=None):
    rows = index.values()
    closing = next((r for r in reversed(rows) if r["source"] == source and r["kind"] == "WriterScanCompleted"
                    and (completed is None or r["id"] == completed)), None)
    require(closing, "missing completed writer scan")
    data, refs = closing["data"], closing["inputs"]
    pages = _scan_pages(index, closing)
    cut = index[refs[0]]
    repo = source[len(STATE):]
    require(cut["data"]["source"] == "writer/" + repo and cut["data"]["through"] == data["through"],
            "wrong writer cutoff")
    progress = writer_events.progress(rows, cut=cut["id"])
    commands, submissions, deliveries = [], [], []
    seen_events = set()
    for page in pages:
        require(page["key"] == key("state-page", page["inputs"]), "wrong state page")
        for ident in page["inputs"]:
            row = index[ident]
            parent, = row["inputs"]
            original = index[parent]
            kind, detail = row["kind"], row["data"]
            require(row["source"] == source and row["version"] == 1 and kind in KINDS
                    and detail["state"] in KINDS[kind] and row["key"] == key(kind, parent, detail)
                    and original["source"] == "writer/" + repo and original["data"]["seq"] <= data["through"],
                    "wrong source for observed state")
            entry = dict(event=ident, kind=kind, writerEvent=parent, native=original["key"], **detail)
            seen_events.add(ident)
            if kind == "CommandStateObserved":
                commands.append((original, entry))
            elif kind == "SubmissionStateObserved":
                submissions.append((original, entry))
            else:
                deliveries.append(entry)
    require(len(commands) + len(submissions) + len(deliveries) == data["entries"] == len(seen_events),
            "incomplete writer state")
    actual = [(r["native"], r["consumer"], r["state"], r["tries"]) for r in deliveries]
    expected = [(r["event"], r["consumer"], r["state"], r["tries"]) for r in progress["deliveries"]]
    require(actual == expected, "state snapshot and writer deliveries disagree")
    # Keep the native SQL order in status and the parity check. Delivery
    # order has already been verified above and must remain untouched.
    commands.sort(key=lambda item: item[0]["data"]["payload"]["command"])
    submissions.sort(key=lambda item: item[0]["data"]["payload"]["attempt"])
    entries = [*(e for _, e in commands), *(e for _, e in submissions), *deliveries]
    return dict(scan=closing["id"], cut=cut["id"], **data, consumers=progress["consumers"], states=entries)


def read(history, *, at=None, offline=None, scan=None):
    require(scan is None or isinstance(scan, str) and bool(scan), "invalid writer scan ID")
    rows = history.read(at=at, offline=offline, source_prefixes=["writer/", STATE], sources="writer-progress")
    sources = {r["source"] for r in rows if r["kind"] == "WriterScanCompleted" and r["source"].startswith(STATE)
               and (scan is None or r["id"] == scan)}
    require(len(sources) == 1, "choose exactly one writer scan")
    return _checked_state(_index(rows), sources.pop(), scan)


def observe(authority, history, *, reviews=False, queue=False, execution_jobs=(), queue_cache=None):
    if execution_jobs:
        import execution_observer
        execution_jobs = execution_observer.selection(execution_jobs)
    repo, records, deliveries, states, consumers, pending = read_source(authority)
    require(records, "empty writer ledger")
    source = STATE + repo
    if queue:
        import queue_events
    prior = history.read(source_prefixes=["writer/", "writer-detail/", STATE, "java/", "collector/"],
                         sources=["writer-progress", queue_events.SOURCE] if queue else "writer-progress")
    existing = _index(prior)
    links = writer_events.evidence_links(prior, records, deliveries)
    group = Group(history)
    cut = writer_events.snapshot(group, records, deliveries, links=links)
    # Add context without changing v1 occurrence identities or provenance.
    progress = group.rows.pop()
    _check_columns(group.rows)
    cut = _delivery_cut(existing, progress, cut)
    details = writer_details.details(group, records)
    group.rows.append(progress)
    scan, added = _publish(history, existing, group, cut, source, states, pending, records)
    # The first read verified a single journal head. Reuse it only when
    # it already contained this scan. A concurrent import can also add zero.
    if not added and scan in existing:
        checked = _checked_state(existing, source, scan)
    else:
        checked = read(history, scan=scan)
    require(checked["consumers"] == consumers and len(checked["states"]) == len(states)
            and all(r["native"] == owner and r["kind"] == kind and _same(data, r)
                    for r, (owner, kind, data) in zip(checked["states"], states)),
            "native and recorded progress differ")
    result = dict(schema="itl-writer-observation/v1", scan=scan, cut=cut, added=added, journalPending=pending,
                  records=len(records), kinds=dict(Counter(r["kind"] for r in records)), details=details,
                  states=dict(Counter(kind for _, kind, _ in states)), through=checked["through"])
    if execution_jobs:
        result["executions"] = execution_observer.observe(authority, records, history, execution_jobs)
    if reviews:
        import review_observer
        result["reviews"] = review_observer.observe(authority, records, history)
    if queue:
        try:
            result["queue"] = queue_events.observe(authority, records, history, recorded=prior, cache=queue_cache)
        except Exception as exc:
            if queue_cache is None:
                raise
            # Maintenance still has a verified writer cut. Preserve it and
            # let the next pass retry the supplemental evidence.
            result["queue"] = shown(exc)
    return result


def _stamp(authority):
    db = authority.directory / "events.sqlite"
    wal = db.with_name(db.name + "-wal")
    meta = []
    for path in (db, wal):
        try:
            s = path.stat()
        except FileNotFoundError:
            continue
        meta.append((s.st_dev, s.st_ino, s.st_size, s.st_ctime_ns))
    return (authority.ref(JOURNAL), *meta)


def follow(authority, history, *, polls=None, interval=30, reviews=False, queue=False, execution_jobs=()):
    """One reader, outside the service and the writer's locks. An idle pass has no ITL writes."""
    require(polls is None or type(polls) is int and polls > 0, "invalid poll limit")
    require(type(interval) in (int, float) and 1 <= interval <= 3600, "invalid interval")
    path = authority.root.resolve()
    baseline = authority.ref(BASE)
    require(baseline, "missing writer baseline")
    git = (path / ".git").lstat()
    binding = (git.st_dev, git.st_ino, authority.directory.resolve())
    previous = None
    while True:
        require(history.root == path, "different writer destination")
        git = (path / ".git").lstat()
        require(baseline == authority.ref(BASE)
                and binding == (git.st_dev, git.st_ino, authority.directory.resolve()), "writer source changed")
        stamp = _stamp(authority)
        if stamp != previous:
            result = observe(authority, history, reviews=reviews, queue=queue, execution_jobs=execution_jobs)
            previous = stamp
            yield result
        if polls is not None:
            polls -= 1
            if polls == 0:
                return
        time.sleep(interval)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    for name in ("record", "follow", "status"):
        command = actions.add_parser(name)
        command.add_argument("--itl", required=True, type=Path, help="absolute trusted ITL executable")
        command.add_argument("--worktree", type=Path, default=Path.cwd(), help="writer worktree and ITL destination")
        command.add_argument("--json", action="store_true")
        if name == "status":
            command.add_argument("--offline", type=Path)
            command.add_argument("--at")
            command.add_argument("--scan")
        else:
            command.add_argument("--reviews", action="store_true", help="check accepted review pins after each scan")
            command.add_argument("--execution-job", action="append", default=[], metavar="JOB",
                                 help="verify a selected collected Java execution before review (repeatable)")
            command.add_argument("--queue", action="store_true", help="read committed queue lifecycle records")
        if name == "follow":
            command.add_argument("--interval", type=float, default=30)
            command.add_argument("--polls", type=int)
    args = parser.parse_args()
    # The CLI only reads already-local source objects. A partial clone
    # missing an input must not contact a promisor remote during observation.
    os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_OPTIONAL_LOCKS="0")
    try:
        require(args.itl.is_absolute(), "expected absolute ITL executable")
        history = Events(args.worktree, args.itl, timeout=45)
        if args.action == "status":
            answer = read(history, offline=args.offline, at=args.at, scan=args.scan)
            if args.json:
                print(json.dumps(answer, sort_keys=True))
            else:
                print("Writer through", answer["through"], "· Git reconciliation pending", answer["journalPending"])
                for kind in sorted(KINDS):
                    print(kind, dict(Counter(r["state"] for r in answer["states"] if r["kind"] == kind)))
            return 0
        authority = Authority(history.root)
        require(Path(os.fsdecode(authority.call("rev-parse", "--show-toplevel")).strip()) == history.root,
                "expected exact writer worktree root")
        polls = 1 if args.action == "record" else args.polls
        incomplete = False
        for result in follow(authority, history, polls=polls, interval=getattr(args, "interval", 30),
                             reviews=args.reviews, queue=args.queue, execution_jobs=args.execution_job):
            gaps = sum(len(result.get(name, {}).get("gaps", ())) for name in ("reviews", "queue", "executions"))
            incomplete |= bool(gaps)
            if args.json:
                print(json.dumps(result, sort_keys=True), flush=True)
            else:
                if opened := result.get("reviews", {}).get("openSelectors"):
                    print("Published open selector sides", sum(r["sides"] for r in opened),
                          "· separate local rechecks only", flush=True)
                if "executions" in result:
                    extra = result["executions"]
                    print("Receipts checked", extra["receipts"], "· executions checked", extra["checked"],
                          "· executions skipped", len(extra["skipped"]),
                          "· new observations", extra["added"], flush=True)
                print("Writer through", result["through"], "· source events", result["records"],
                      "· new writer observations", result["added"], "· Git reconciliation pending", result["journalPending"],
                      "· supplemental gaps", gaps, "· scan", result["scan"], "· delivery cut", result["cut"], flush=True)
        return int(incomplete)
    except KeyboardInterrupt:
        return 130
    except (OSError, sqlite3.Error, TypeError, KeyError, ValueError, IndexError, AttributeError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Writer observation unavailable ({type(exc).__name__}). Check source and ITL pins. "
                       "An incomplete append may have committed a prefix. Do not retry writer work.\n")


if __name__ == "__main__":
    sys.exit(main())
