"""Read each journal independently. Only validated identities may cross a stream boundary."""
from collections import Counter, defaultdict
import re

import factory_events as factory
import claim_events
import client_events
import job_evidence
import job_input_events
import run_events


def _ref(stream, event):
    return dict(stream=stream, event=event)


def _key(row, fields):
    return tuple(row[name] for name in fields.split())


_TURN = "stream session client number promptSha256"
_DISPATCH = _TURN + " selection invocation legBinding"


def _turn_fields(item):
    # Incomplete managed identities must never fall back to the prompt alone.
    return _DISPATCH if "selection" in item or "legBinding" in item else _TURN


def _match(unit, roster, observed, fields, available, *, shared=False):
    """Plan facts can serve multiple checks. Client selections cannot be divided between attempts."""
    def key(row, names):
        values = tuple(row.get(k) for k in names.split())
        return values if None not in values else None

    requested = [fields(item) for item in roster]
    index = defaultdict(list)
    for names in set(requested):
        for row in observed:
            if ident := key(row, names):
                index[ident].append(row)
    identities = [key(item, names) for item, names in zip(roster, requested)]
    counts = Counter(identities)
    linked = set()
    comparisons = []
    for item, names, ident in zip(roster, requested, identities):
        matches = index.get(ident, [])
        if item["stream"] not in available:
            status = "unavailable"
        elif ident is None:
            status = "unknown"
        elif not matches:
            status = "missing" if item.get("due") is True else "pending"
        elif len(matches) != 1 or (not shared and counts[ident] != 1):
            status = "ambiguous"
        elif names == _TURN and (exact := key(matches[0], _DISPATCH)) and counts[exact]:
            # A unique dispatch already identifies this observation. A second,
            # prompt-only claim cannot count the same physical attempt again.
            status = "ambiguous"
        else:
            status = "shared fact" if counts[ident] > 1 else "matched"
            linked.add((item["stream"], matches[0]["event"]))
        comparisons.append(dict(expected=item["ref"], state=status, stream=item["stream"],
                                observed=[r["event"] for r in matches]))
    return dict(unit=unit, knownCalls=len(roster), totalCalls=None, facts=len(observed),
                matchedFacts=len(linked), comparisons=comparisons, observations=observed,
                unmatched=[_ref(r["stream"], r["event"]) for r in observed
                           if (r["stream"], r["event"]) not in linked])


def plan_operations(rows, subjects, gap):
    """Only join an outcome to its exact earlier request in this stream."""
    starts, start_ids, finished, observed = {}, set(), set(), {}
    for row in rows:
        if row["source"] != "plan-attempts":
            continue
        data, refs = row["data"], row["inputs"]
        attempt = data.get("attempt") if isinstance(data, dict) else None
        operation = data.get("operation") if isinstance(data, dict) else None
        valid_refs = isinstance(refs, list) and all(isinstance(i, str) for i in refs)
        if (subjects is not None and not (isinstance(attempt, str) and attempt in starts)
                and not (valid_refs and any(i in subjects or i in start_ids for i in refs))):
            continue
        if (not valid_refs or type(row["version"]) is not int or row["version"] != 1
                or not isinstance(attempt, str) or not re.fullmatch("[0-9a-f]{32}", attempt)
                or operation not in ("check", "revise") or not isinstance(row["key"], str)
                or row["id"] != factory.identity(row["source"], row["key"])):
            gap(row)
            continue
        if row["kind"] == "PlanOperationAttempted":
            if (row["key"] != attempt or data.keys() != {"attempt", "operation"}
                    or len(refs) > 2 or attempt in starts):
                gap(row)
                continue
            starts[attempt] = row
            start_ids.add(row["id"])
            if not row.get("_prior"):
                observed[attempt] = dict(event=row["id"], operation=operation, outcome="unconfirmed")
            continue
        if row.get("_prior"):
            if row["kind"] == "PlanOperationFinished" and row["key"] == attempt + "/result":
                finished.add(attempt)
            continue
        start = starts.get(attempt)
        result = data.get("outcome")
        success = ("checked", "blocked") if operation == "check" else ("applied",)
        if (row["kind"] != "PlanOperationFinished" or row["key"] != attempt + "/result" or not start
                or attempt in finished or operation != start["data"]["operation"]
                or refs != [start["id"], *start["inputs"]]
                or not data.keys() <= {"attempt", "operation", "outcome", "exit", "caseSha256", "planSha256",
                                       "revision", "rosterError"}
                or ("rosterError" in data and (data["rosterError"] not in ("denied", "unconfirmed")
                                               or result not in (*success, "failed")
                                               or (result in success and "planSha256" not in data)))
                or result not in (*success, "rejected", "failed") or type(data.get("exit")) is not int
                or data["exit"] != (0 if result in success else 2)
                or any(not isinstance(data[k], str) or not re.fullmatch("[0-9a-f]{64}", data[k])
                       for k in ("caseSha256", "planSha256") if k in data)
                or ("planSha256" in data and "caseSha256" not in data)
                or (result in success and "caseSha256" not in data)
                or ("revision" in data and result != "applied")
                or (result == "applied" and (type(data.get("revision")) is not int or data["revision"] < 1
                                             or "planSha256" not in data))):
            gap(row)
            continue
        finished.add(attempt)
        observed[attempt] = dict(event=start["id"], operation=operation, outcome=result, finish=row["id"],
                                 prior=bool(start.get("_prior")), **factory.fields(data, "caseSha256 planSha256 rosterError"))
    return list(observed.values())


def _with_context(history, rows, scoped):
    """Keep only context for selected calls and receipts. Earlier observations are never new work."""
    # The full history has already passed job_activity. Supplemental collector
    # rows cannot stand alone when their receipt predates the interval.
    rows = [r for r in rows if not (r["source"].startswith("collector/")
                                   and r["kind"] in job_input_events.KINDS)]
    needed = set()
    for row in rows:
        source, kind = row["source"], row["kind"]
        if (source.startswith("job-attempts/")
                or (source in ("jobs/direct", "jobs/batch") and kind in ("JobSubmitted", "BatchSubmitted"))
                or (source.startswith("collector/") and kind == "JobCollected")):
            needed.update(row["inputs"])
    # Follow explicit dependencies in reverse journal order. Supply can
    # reference a separate Claude stream. A binding can itself be post-cut.
    keep = set()
    for row in reversed(history):
        if row["id"] not in needed:
            continue
        source, kind = row["source"], row["kind"]
        if (source.startswith("job-attempts/")
                or (source in client_events.CLIENTS and kind in ("ContextSelected", "ContextSupplied", "ThreadBound"))
                or (source == client_events.STREAM and kind == "TurnObserved")
                or (source.startswith("collector/") and kind == "JobAdmitted")):
            keep.add(row["id"])
            needed.update(row["inputs"])

    # Ambiguity is decided at claim time. Include all earlier markers for
    # an explicitly cited native invocation, including competing labels.
    def referenced(row):
        return (not scoped and (row["source"].startswith("native/") or row["source"] == "native-command")
                and row["inputs"] and row["inputs"][0] in needed)

    return [r for r in history if r.get("_prior") and (r["id"] in keep or referenced(r))] + rows


def project(streams, native, on_gap):
    """The caller supplies full per-stream context, including preceding registrations."""
    turns, actions, controllers, results, editions, finishes = [], [], [], [], [], []
    jobs = {item["job"] for group in ("jobs", "results", "history") for item in native.get(group, [])}
    refusals = []
    roster = {(r["stream"], "jobs/" + r["route"], r["attempt"]) for r in native.get("calls", [])}
    jobs.update(r["job"] for r in native.get("calls", []) if r.get("job"))
    cases = {(r["case"], r["planSha256"]) for group in ("registrations", "plans")
             for r in native.get(group, []) if not r.get("call") and r.get("case") is not None
             and r.get("planSha256") is not None}
    candidates = defaultdict(set)
    for item in native.get("turns", []):
        fields = _turn_fields(item)
        if all(item.get(k) is not None for k in fields.split()):
            candidates[fields].add(_key(item, fields))
    scoped = "legs" in native
    local, job_sources, operations = {}, set(), []
    for stream, rows in streams.items():
        def gap(row):
            on_gap(stream, row)

        prior = {r["id"] for r in rows if r.get("_prior")}
        clients, groups = factory.job_activity(rows, evidence=False, plans=False, on_gap=gap)
        checked = job_evidence.connect(rows, groups, on_gap=gap)
        if checked is None:
            # A stream without a collector can still have claims and published editions.
            checked = job_evidence.Evidence.for_plans(
                {r["id"]: r for r in rows if r["version"] == 1}, on_gap=gap, include_unlinked=False)
        legs = run_events.legs(rows, clients, on_gap=gap)
        assigned = {}
        submitted = defaultdict(list)
        for row in rows:
            if (row["kind"] != "SubmissionRecorded" or row["version"] != 1
                    or not row["source"].startswith("writer/") or len(row["inputs"]) != 2):
                continue
            payload = row["data"].get("payload")
            if (not isinstance(payload, dict) or "writer/" + str(payload.get("repository")) != row["source"]
                    or not isinstance(payload.get("candidate"), str)
                    or not re.fullmatch("[0-9a-f]{40}", payload["candidate"])
                    or row["id"] != factory.identity(row["source"], row["key"])):
                gap(row)
                continue
            submitted[tuple(row["inputs"])].append(dict(event=row["id"], candidate=payload["candidate"]))
        subjects = set()
        for expected in native.get("legs", []):
            if expected["stream"] != stream:
                continue
            matches = [l for l in legs if l["repository"] == expected["repository"]
                       and l["command"] == expected["command"]]
            leg = matches[0] if len(matches) == 1 else None
            state = "missing" if expected.get("due") is True else "unknown"
            if leg:
                state = "unbound"
                if leg.get("binding"):
                    keys = "run phase session parent memberGeneration"
                    identity = "briefId revision definitionSha256"
                    if (_key(expected, keys) == _key(leg, keys)
                            and expected.get("entry", leg["entry"]) == leg["entry"]
                            and expected.get("leg", leg["leg"]) == leg["leg"]
                            and all(leg["brief"].get(k) == expected["brief"][k] for k in identity.split())):
                        state = "matched"
                        for turn in leg["turns"]:
                            assigned[turn["selection"]] = bool(leg["end"])
                    else:
                        state = "conflict"
            controllers.append(dict(stream=stream, expected=expected["ref"], state=state,
                                    binding=leg and leg["binding"], ended=bool(leg and leg["end"]),
                                    expectedEnd=expected.get("ended"), end=leg and leg["end"],
                                    compactions=leg.get("compactions", []) if state == "matched" else [],
                                    recording=leg.get("recording") if state == "matched" else None,
                                    run=expected["run"], phase=expected["phase"], leg=expected.get("leg"),
                                    selections=len(leg["turns"]) if state == "matched" else None,
                                    **{name: [r for r in leg.get(name, []) if r["event"] not in prior]
                                       if state == "matched" else []
                                       for name in ("results", "cycleDecisions", "compactionPolicy")}))
        for turn in clients:
            ident = turn["selection"]
            if scoped and ident not in assigned:
                if not any((stream, *(turn.get(k) for k in names.split()[1:])) in keys
                           for names, keys in candidates.items()):
                    continue
            # A new submission can belong to a turn selected before the lower boundary.
            subjects.update(turn[k] for k in ("selection", "supplied", "binding") if turn.get(k))
            job_sources.update((stream, sub) for sub in turn["submissions"] if sub not in prior)
            if ident in prior:
                continue
            tools = turn["tools"]
            turns.append(dict(stream=stream, event=ident, **({"selection": ident} if _DISPATCH in candidates else {}),
                              supplied=turn.get("supplied"),
                              binding=turn.get("binding"), result=turn.get("result"),
                              interrupted=bool(turn.get("interruption")), tools=len(tools),
                              interruption=turn.get("interruption"), controllerBound=ident in assigned,
                              controllerEnded=assigned.get(ident), policy=turn.get("policy"),
                              candidates=submitted.get((turn.get("invocation"), ident), []),
                              **factory.fields(turn, "invocation itlSession cycle purpose legBinding streamStatus progress captureFailure rosterError"),
                              toolEvents=[t[k] for t in tools for k in ("start", "finish") if t.get(k)],
                              paired=sum(bool(t.get("start") and t.get("finish")) for t in tools),
                              **{k: turn.get(k) for k in ("client", "session", "promptSha256", "number")}))
        operations.extend(dict(stream=stream, **item) for item in plan_operations(
            rows, subjects if scoped else None, gap))
        for plan in claim_events.checked_plans(checked):
            for action in plan["actions"]:
                if action["event"] in prior:
                    continue
                if not scoped or action.get("selection") in subjects or (plan["case"], plan["planSha256"]) in cases:
                    actions.append(dict(stream=stream, case=plan["case"], **action))
        for row in rows:
            if row.get("_prior") or row["source"] not in (
                    "job-attempts/direct", "job-attempts/batch", "jobs/direct", "jobs/batch"):
                continue
            start = row["source"].startswith("job-attempts/")
            attempt = row["key"] if start else row["data"].get("attempt")
            source = row["source"].replace("job-attempts/", "jobs/", 1)
            if isinstance(attempt, str) and ((stream, source, attempt) in roster
                    or (start and subjects.intersection(row["inputs"]))):
                job_sources.add((stream, row["id"]))
        for group in groups:
            if any((stream, r["submission"]) in job_sources for r in group["requests"]):
                jobs.add(group["job"])
            refusals.extend(dict(stream=stream, **r) for r in group.get("refusals", []) if r["event"] not in prior)
            results.extend((stream, group["job"], r) for r in group["results"] if r["event"] not in prior)
            for finish in group.get("runnerFinishes", []):
                if finish["event"] not in prior or (finish.get("stage") and finish["stage"] not in prior):
                    finishes.append((stream, group["job"], finish))
        for edition in checked.editions.values():
            if edition["event"] not in prior:
                writer = checked.rows[edition["event"]]
                ref = writer["key"] if factory.identity(writer["source"], writer["key"]) == edition["event"] else None
                editions.append(dict(stream=stream, writerRef=ref, **edition))
        # These supplemental edges were checked with full stream context.
        # Re-reading just a suffix can drop the open or the original receipt.
        local[stream] = [r for r in rows if not r.get("_prior") and not r["source"].startswith("runner-attempts/")
                         and r["kind"] != "CollectedStageRecorded"]

    # A worker's receipt may be visible only in integration. Resolve the request scope
    # first, independently of which worktree the operator lists first in the manifest.
    if scoped:
        for stream, rows in local.items():
            submissions = {ref for name, ref in job_sources if name == stream}
            for row in rows:
                if row["source"] not in ("jobs/direct", "jobs/batch"):
                    continue
                data = row["data"]
                if (row["source"] == "jobs/direct" and row["kind"] == "JobSubmitted"
                        and isinstance(data.get("job"), str) and data["job"] in jobs):
                    submissions.add(row["id"])
                result = data.get("returned")
                if (row["kind"] == "JobResolved" and row["inputs"] and isinstance(result, dict)
                        and isinstance(result.get("job"), str) and result["job"] in jobs):
                    submissions.add(row["inputs"][0])

            # Start evidence can predate the worker response. Include the pair
            # together only when there is an explicit input.
            for row in rows:
                if row["id"] in submissions and row["source"] in ("jobs/direct", "jobs/batch"):
                    submissions.update(row["inputs"])

            def included(row):
                if row["source"].startswith("native/") or row["source"] == "native-command":
                    return False
                if row["source"].startswith(("collector/", "runner-admission/")):
                    return row["source"].split("/", 1)[1] in jobs
                if row["source"] in ("jobs/direct", "jobs/batch", "job-attempts/direct", "job-attempts/batch"):
                    return row["id"] in submissions or (row["kind"] == "JobResolved" and
                                                         any(i in submissions for i in row["inputs"]))
                return True
            local[stream] = [r for r in rows if included(r)]
    for stream, rows in local.items():
        if any(r.get("_prior") for r in streams[stream]):
            local[stream] = _with_context(streams[stream], rows, scoped)
    for leg in native.get("legs", []):
        if leg["stream"] not in streams:
            controllers.append(dict(stream=leg["stream"], expected=leg["ref"], state="unavailable"))
    attempts = _match("selection", native.get("turns", []), turns, _turn_fields, streams)
    plans = _match("plan", native.get("plans", []), actions,
                   lambda _: "stream case kind planSha256 selection", streams, shared=True)
    plans.update(operations=operations, observedCalls=sum(not r.get("prior") for r in operations))
    selected = [(s, j, r) for s, j, r in results if not scoped or j in jobs]
    runner = []
    if finishes:
        import attempt_observer
        collected = defaultdict(list)
        for stream, job, result in selected:
            if result.get("stagedSha256"):
                collected[job, result["stagedSha256"]].append((stream, result))
        for stream, job, finish in finishes:
            if scoped and job not in jobs:
                continue
            links = [_ref(origin, result["event"]) for origin, result in collected.get((job, finish.get("stagedSha256")), ())
                     if attempt_observer.matches(finish, result)]
            runner.append(dict(stream=stream, job=job, **{**finish, "receipts": links}))
    import brief_evidence
    return local, dict(controllers=controllers, clients=attempts, plans=plans, runnerFinishes=runner,
                       admissionRefusals=[r for r in refusals if not scoped or r["job"] in jobs],
                       commits=brief_evidence.commits(turns, streams, native),
                       queue=brief_evidence.queue(streams, native, on_gap),
                       reviews=reviews(selected, editions, native))


def _delivery_lookup(deliveries):
    """Index edition fields only when their receipt is relevant, preserving required-field checks."""
    pending = defaultdict(list)
    for ack in deliveries:
        if ack.get("ref"):
            pending[_key(ack, "job receipt sourceCommit")].append(ack)
    indexed = defaultdict(list)

    def lookup(pin, edition, reference):
        for ack in pending.pop(pin, ()):
            key = pin, _key(ack, "case revision reviewSha256"), ack.get("edition"), ack.get("stream")
            indexed[key].append(ack["ref"])
        key = pin, _key(edition, "case revision reviewSha256"), reference, edition.get("stream")
        return indexed.get(key, ())

    return lookup


def reviews(results, editions, native):
    """One chain per exact result and assessment. Acceptance and delivery have different witnesses."""
    views = [*editions, *native.get("editions", [])]
    outside = {(r["job"], r["receipt"]) for r in native.get("results", []) if r.get("assessment") == "inapplicable"}
    # Limit the index to selected receipts. Each view counts at most once
    # per pin, and no further entries are relevant once all pins matched.
    results = tuple(results)
    by_pin = {(job, r["receipt"], r["sourceCommit"]): [] for _, job, r in results}
    if by_pin:
        for view in views:
            matched = set()
            for receipt in view["receipts"]:
                pin = _key(receipt, "job receipt sourceCommit")
                if pin in by_pin and pin not in matched:
                    by_pin[pin].append(view)
                    matched.add(pin)
                    if len(matched) == len(by_pin):
                        break
    delivery_refs = None
    chains = []
    for stream, job, result in results:
        pin = (job, result["receipt"], result["sourceCommit"])
        selected = by_pin[pin]
        judgments = result.get("judgments", [])
        for plan in result.get("plans", []) or [None]:
            chain = dict(job=job, receipt=pin[1], sourceCommit=pin[2], result=_ref(stream, result["event"]),
                         execution=None, judgments=[], accepted=[], delivered=[], strongest="collector receipt")
            chains.append(chain)
            if plan is None:
                chain["inapplicable"] = (job, pin[1]) in outside
                chain["firstMissing"] = "inapplicable" if chain["inapplicable"] else "Java registration and execution"
                continue
            chain.update(case=plan["case"], planSha256=plan["planSha256"],
                         execution=_ref(stream, plan["execution"]), strongest="registered execution",
                         registrations=[_ref(stream, r["event"]) for r in plan.get("registrations", [])])
            outputs = {r["event"]: r for r in result.get("outputs", []) if r.get("execution") == plan["execution"]}
            delivered = {}
            for judgment in judgments:
                if (judgment["case"] != plan["case"] or not judgment["inputs"]
                        or not all(i in outputs for i in judgment["inputs"])):
                    continue
                chain["judgments"].append(dict(stream=stream, **judgment))
                witnessed = {}
                for edition in selected:
                    if (edition["case"] != plan["case"] or not edition.get("revision")
                            or not edition.get("reviewSha256") or edition["reviewSha256"] != judgment["reviewSha256"]):
                        continue
                    proof = dict(**factory.fields(edition, "stream event ref case revision reviewSha256"),
                                 judgment=_ref(stream, judgment["event"]))
                    # An independent roster can name the very publication
                    # already mirrored in the journal. Keep both handles and
                    # check acknowledgments in each namespace, but count the
                    # one acceptance only once. Equal review bytes alone do
                    # not establish that two publications are the same.
                    prior = witnessed.get((edition.get("ref"), edition["revision"]))
                    if prior and edition.get("stream", prior["stream"]) == prior["stream"]:
                        prior["ref"] = edition["ref"]
                    else:
                        chain["accepted"].append(proof)
                    if edition.get("writerRef") and edition.get("stream") and edition.get("event"):
                        witnessed[edition["writerRef"], edition["revision"]] = proof
                    reference = edition.get("ref") or (edition.get("stream") and edition.get("event"))
                    if reference and native.get("deliveries"):
                        if delivery_refs is None:
                            delivery_refs = _delivery_lookup(native["deliveries"])
                        for ref in delivery_refs(pin, edition, reference):
                            delivered[ref] = None
            chain["delivered"] = list(delivered)
            for stage, label in (("judgments", "recorded judgment"), ("accepted", "accepted review"),
                                 ("delivered", "delivery receipt")):
                if chain[stage]:
                    chain["strongest"] = label
            chain["firstMissing"] = next((stage for stage in ("judgments", "accepted", "delivered")
                                          if not chain[stage]), None)
    for result in native.get("results", []):
        if _key(result, "job receipt sourceCommit") not in by_pin:
            chains.append(dict(job=result["job"], receipt=result["receipt"], sourceCommit=result["sourceCommit"],
                               native=result["ref"], strongest="independent receipt", firstMissing="no matching ITL receipt"))
    return chains
