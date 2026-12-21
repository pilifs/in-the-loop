"""Compare independent submission and receipt records with separately verified ITL cuts."""
from collections import Counter, defaultdict

from factory_events import fields, identity, job_activity, job_events
import attempt_roster


_ROUTES = {"jobs/direct": "JobSubmitted", "jobs/batch": "BatchSubmitted"}


def _ref(row):
    return fields(row, "stream event")


def _required(row, keys):
    if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k] for k in keys.split()):
        raise ValueError(f"expected nonempty evidence fields {keys}")
    if "due" in row and type(row["due"]) is not bool:
        raise ValueError("expected an explicit boolean for cutoff eligibility")


def _dispute(call):
    """Keep the observed return, but do not credit its work or attribute a receipt."""
    call["publication"] = "conflict"
    call["turns"] = []
    for row in call["rows"]:
        row["disputed"] = True


def _observed(stream, rows, on_gap, invalid):
    """Keep unresolved submissions too. progress() only groups resolved requests by job."""
    rejected = set()

    def gap(row):
        if row["id"] not in rejected:
            rejected.add(row["id"])
            source, kind = row["source"], row["kind"]
            if source in attempt_roster.ROUTES and kind == attempt_roster.ROUTES[source][0]:
                # The occurrence key survives a missing or damaged payload.
                invalid[stream, source.split("/", 1)[1], row["key"]].append(dict(stream=stream, event=row["id"]))
            elif kind == _ROUTES.get(source):
                attempt = row["data"].get("attempt")
                if isinstance(attempt, str):
                    invalid[stream, source[5:], attempt].append(dict(stream=stream, event=row["id"]))
            on_gap(stream, row)

    turns, groups = job_activity(rows, evidence=False, plans=False, on_gap=gap)
    calls = {}
    for row in rows:
        source = row["source"]
        if (row["version"] == 1 and row["kind"] == _ROUTES.get(source) and row["id"] not in rejected):
            data = row["data"]
            key = "job" if source == "jobs/direct" else "batch"
            calls[row["id"]] = dict(stream=stream, event=row["id"], route=source[5:], status="unmatched",
                                     turns=[], rows=[], **fields(data, "request attempt manifest " + key))
    for turn in turns:
        if turn["selection"]:
            for event in turn["submissions"]:
                if event in calls and turn["selection"] not in calls[event]["turns"]:
                    calls[event]["turns"].append(turn["selection"])
    results, resolved = [], {}
    for group in groups:
        job = group["job"]
        for request in group["requests"]:
            resolved[request["event"]] = job, request
        for r in group["results"]:
            results.append(dict(stream=stream, job=job,
                                **fields(r, "event receipt status spec batch sourceCommit attempt admittedAt collectedAt")))
    # The projection groups by job. A reused job may precede this entire
    # batch, so restore the order of rows from the original stream.
    for row in rows:
        if row["id"] in resolved:
            job, request = resolved[row["id"]]
            call = calls[request["submission"]]
            call["rows"].append(dict(job=job, stream=stream,
                                     **fields(request, "action spec batch row work event supersedes mapAdvanced")))
    observed = _combine(stream, rows, calls, turns, gap)
    if any(r["source"].startswith("native/") for r in rows):
        import native_session
        actions = {a["event"]: a for s in native_session.reports(rows, on_gap=gap) for a in s["actions"]}
        for call in observed:
            if call.get("publication") == "conflict":
                continue
            context = actions.get(call["event"])
            if call.get("start") and call["publication"] == "confirmed":
                if actions.get(call["start"], {}).get("tool") != (context and context["tool"]):
                    _dispute(call)
                    continue
            if not context:
                continue
            call["nativeContext"] = fields(context, "tool prompt")
            if context["prompt"] and context["prompt"] not in call["turns"]:
                call["turns"].append(context["prompt"])
    return observed, results


def _combine(stream, rows, calls, turns, gap):
    """An intent is a physical call, even if publication or the acknowledgement was lost.

    A shared attempt ID needs the explicit input too. Never manufacture a
    submission, resolution or caller from an unconfirmed pre-publication row.
    """
    known = {turn[field]: turn["selection"] for turn in turns if turn["selection"]
             for field in ("selection", "supplied", "binding") if turn.get(field)}
    by_id = {row["id"]: row for row in rows}
    rejected_starts = set()
    for row in rows:
        if row["source"] not in attempt_roster.ROUTES:
            continue
        try:
            start = attempt_roster.checked(row)
            if row["id"] != identity(row["source"], row["key"]):
                raise ValueError("wrong start identity")
            if "rosterError" in row["data"]:
                if row["data"]["rosterError"] not in ("denied", "unconfirmed"):
                    raise ValueError("invalid receipt diagnostic")
                if not row.get("_prior"):
                    start["rosterError"] = row["data"]["rosterError"]
        except (KeyError, TypeError, ValueError):
            rejected_starts.add(row["id"])
            gap(row)
            continue
        route, attempt, ref = start["route"], start["attempt"], row["id"]
        if route == "batch":
            start["requestedRows"] = start.pop("rows")
        scoped = list(dict.fromkeys(known[i] for i in row["inputs"] if i in known))
        outcome = identity("jobs/" + route, attempt)
        call = calls.get(outcome)
        if call is None:
            if row.get("_prior"):
                continue
            calls[ref] = dict(stream=stream, event=ref, start=ref, publication="unconfirmed",
                              status="unmatched", rows=[], turns=scoped, **start)
            continue
        submitted = by_id[outcome]
        if row.get("_prior"):
            call["startPrior"] = True
        target = "job" if route == "direct" else "batch"
        exact = (ref in submitted["inputs"] and call[target] == start[target]
                 and call["attempt"] == attempt and set(call["turns"]) == set(scoped))
        if route == "batch":
            exact &= submitted["data"].get("manifest") == start["manifest"]
        call.update(start=ref, **fields(start, "requestedSpec operation requestedRows manifest rosterError"))
        if exact:
            call["publication"] = "confirmed"
        else:
            _dispute(call)
    # A bad start must not turn a disputed publication into a legacy
    # submission that can claim a different turn. Follow only explicit inputs.
    if rejected_starts:
        for ref, call in calls.items():
            if call.get("publication") == "unconfirmed":
                continue
            if cited := [i for i in by_id[ref]["inputs"] if i in rejected_starts]:
                call["invalidStarts"] = cited
                _dispute(call)
    return list(calls.values())


def _absent(row, streams):
    if row.get("stream") is None:
        return "unknown"
    if row["stream"] not in streams:
        return "unavailable"
    return "missing" if row.get("due") is True else "unknown"


def _call_key(call):
    return call["stream"], call["route"], call["attempt"]


def _check_return(call, roster, finding):
    """Check the returned work against the start, or its independent copy."""
    rows = call["rows"]
    if call.get("publication") == "unconfirmed":
        return
    intent = call if call.get("start") else roster
    expected = [dict(stream=call["stream"], event=call["start"])] if call.get("start") else []
    if roster:
        expected.append(roster["ref"])
    if call["route"] == "direct":
        if not rows:
            if call.get("publication") == "confirmed":
                call["publication"] = "partial"
            return
        operation, pin = intent.get("operation"), intent.get("requestedSpec")
        allowed = {"submit": ("write", "reuse"), "resubmit": ("resubmit",), None: ("write", "reuse", "resubmit")}
        returned = rows[0]
        # Reuse returns the older file, whose submission metadata may differ.
        if (len(rows) == 1 and returned["action"] in allowed[operation]
                and (returned["action"] == "reuse" or pin is None or pin == returned["spec"])):
            return
        for row in rows:
            row["disputed"] = True
        call["publication"] = "conflict"
        finding("resolution", call["job"], "conflict", expected, [_ref(r) for r in rows],
                "direct return", "Check the operation, normalized specification and unique return.")
        return

    positions = Counter(r["row"] for r in rows)
    call["distinctRows"] = len(positions)
    count = intent.get("requestedRows")
    if len(positions) == len(rows) and (count is None or len(positions) == count):
        return
    # Missing siblings leave unique rows usable. Two returns at one
    # position cannot settle it. Excess rows need an independent map.
    verified = {r["row"] for r in roster.get("rows", [])}
    for row in rows:
        if positions[row["row"]] > 1 or (count is not None and len(positions) > count and row["row"] not in verified):
            row["disputed"] = True
    if call.get("publication") != "conflict":
        call["publication"] = "partial"
    finding("resolution", call["batch"], "conflict", expected, [_ref(r) for r in rows],
            "batch row count", "Compare distinct returned positions with the requested rows and saved map.")


def _calls(native, observations, streams, invalid, finding):
    indexed = defaultdict(list)
    for call in observations:
        indexed[_call_key(call)].append(call)
    seen = {}
    calls = []
    for row in native.get("calls", []):
        _required(row, "ref stream route attempt")
        if row["route"] not in ("direct", "batch") or _call_key(row) in seen:
            raise ValueError("invalid or duplicate submission attempt")
        seen[_call_key(row)] = row
        if "operation" in row and row["operation"] not in ("submit", "resubmit"):
            raise ValueError("invalid native submission operation")
        if "requestedRows" in row and (type(row["requestedRows"]) is not int or row["requestedRows"] < 1):
            raise ValueError("invalid native batch size")
        target = "job" if row["route"] == "direct" else "batch"
        _required(row, target)
        positions = set()
        for expected in row.get("rows", []):
            _required(expected, "job" if target == "job" else "job batch row work")
            position = expected.get("row") if target == "batch" else None
            if position in positions or expected[target] != row[target]:
                raise ValueError("invalid or duplicate native resolution position")
            positions.add(position)
        candidates = indexed.get(_call_key(row), [])
        refs = [_ref(c) for c in candidates]
        if len(candidates) > 1:
            state = "ambiguous"
        elif not candidates and _call_key(row) in invalid:
            state = "invalid"
            refs = invalid[_call_key(row)]
        elif not candidates:
            state = _absent(row, streams)
        elif candidates[0][target] != row[target]:
            state = "conflict"
        else:
            state = "matched"
            call = candidates[0]
            call["ref"] = row["ref"]
            if row.get("expectStart") and not call.get("start") and _call_key(row) not in invalid:
                finding("attempt", row["attempt"], _absent(row, streams), [row["ref"]], refs,
                        "durable start", "Verify the pre-publication receipt against the worker head.")
            if any(row[k] != call.get(k) for k in ("operation", "requestedSpec", "manifest", "requestedRows")
                   if k in row and (call.get("start") or k == "manifest")):
                state = "conflict"
            # Match a batch return at its position, even if the requested job
            # differed. An interrupted publication may have no returned rows.
            for expected in row.get("rows", []):
                matches = [r for r in call["rows"] if target == "job" or r["row"] == expected["row"]]
                keys = "job action spec" if target == "job" else "job action batch row work"
                if not matches:
                    reason = _absent(row, streams)
                elif len(matches) > 1:
                    reason = "ambiguous"
                elif any(matches[0].get(k) != v for k, v in fields(expected, keys).items()):
                    reason = "conflict"
                else:
                    continue
                for resolution in matches:
                    resolution["disputed"] = True
                finding("resolution", expected["job"], reason, [row["ref"]], [_ref(r) for r in matches],
                        "JobResolved", "Check the exact returned row and disposition at the submission cut.")
        for candidate in candidates:
            candidate["status"] = state
        if state not in ("matched", "invalid"):
            finding("call", row["attempt"], state, [row["ref"]], refs,
                    _ROUTES["jobs/" + row["route"]], "Check the attempt identity and the worker cutoff.")
        calls.append(dict(state=state, observed=refs, **fields(row, "ref stream route attempt job batch due")))
    for call in observations:
        if call["status"] == "unmatched":
            finding("call", call["attempt"], "unmatched", [], [_ref(call)], "independent attempt",
                    "Supply an independent physical call record in this stream.")
        if call.get("publication") == "conflict":
            refs = call.get("invalidStarts") or [call["start"]]
            finding("attempt", call["attempt"], "conflict", [dict(stream=call["stream"], event=ref) for ref in refs],
                    [_ref(call)], "confirmed submission", "Check the attempt input, identity and context.")
        _check_return(call, seen.get(_call_key(call), {}), finding)
        if not call["rows"]:
            finding("call", call["attempt"], "unknown", [call["ref"]] if "ref" in call else [],
                    [_ref(call)], "JobResolved", "Check the saved response or map. A retry is a new call.")
    return calls


def _results(native, observed, streams, finding):
    """A receipt pin can appear in several journals. Keep every location."""
    by_pin = {}
    for row in native.get("results", []):
        _required(row, "ref job spec sourceCommit receipt")
        key = row["job"], row["receipt"]
        if key in by_pin:
            raise ValueError("duplicate independent receipt")
        result = fields(row, "job spec receipt sourceCommit attempt batch status admittedAt collectedAt decisions readinessVerdict")
        by_pin[key] = dict(result, refs=[row["ref"]], observed=[], stream=row.get("stream"),
                           state=_absent(row, streams))
    for row in observed:
        _required(row, "job receipt spec sourceCommit")
        key = row["job"], row["receipt"]
        item = by_pin.setdefault(key, dict(fields(row, "job spec receipt sourceCommit attempt batch status"),
                                            refs=[], observed=[], state="unverified"))
        ref = _ref(row)
        if any(item[k] != row[k] for k in ("spec", "sourceCommit", "attempt", "batch", "status") if k in item):
            finding("result", row["job"], "conflict", item["refs"], [ref],
                    "receipt pins", "Verify the independent receipt bytes, execution attempt and source commit.")
            if item["state"] != "matched":
                item["state"] = "conflict"
            continue
        item["observed"].append(dict(ref, admittedAt=row["admittedAt"], collectedAt=row["collectedAt"]))
        if item["refs"] and item["stream"] in (None, row["stream"]):
            item["state"] = "matched"
    for item in by_pin.values():
        if item["state"] not in ("matched", "conflict"):
            finding("result", item["job"], item["state"], item["refs"], [_ref(r) for r in item["observed"]],
                    "JobCollected" if item["refs"] else "independent receipt",
                    "Check the exact collector result and the recording stream at its own cutoff.")
    return list(by_pin.values())


def _keys(item):
    if item.get("batch") is not None:
        _required(item["batch"], "id row work")
    return job_events.result_keys(item["job"], dict(spec=item.get("spec"), batch=item.get("batch")))


def _job(jobs, name):
    return jobs.setdefault(name, dict(job=name, specifications=[], history=[], requests=[], receipts=[]))


def _work(streams, native, results, finding):
    jobs = {}
    pins = defaultdict(set)
    for spec in native.get("jobs", []):
        _required(spec, "job spec ref")
        name = spec["job"]
        entry = _job(jobs, name)
        entry["specifications"].append(fields(spec, "ref spec batch supersedes"))
        for key in _keys(spec):
            pins[key[:2]].add(key)
    for row in native.get("history", []):
        _required(row, "job batch row work ref")
        name = row["job"]
        _job(jobs, name)["history"].append(fields(row, "ref batch row work"))
        key = job_events.request_key(name, row, batch_request=True)
        pins[key[:2]].add(key)
    associations = defaultdict(list)
    executions = defaultdict(set)
    admissions = set()
    retries = set()
    for result in results:
        name = result["job"]
        entry = _job(jobs, name)
        entry["receipts"].append(result["receipt"])
        result["requesters"] = []
        if result.get("admittedAt") or any(r["admittedAt"] for r in result["observed"]):
            admissions.add((name, result["receipt"]))
        attempt = result.get("attempt") or {}
        executions[name].add(attempt.get("id"))
        if attempt.get("previous") or (type(attempt.get("number")) is int and attempt["number"] > 1):
            retries.add((name, attempt.get("id")))
        for key in _keys(result):
            pins[key[:2]].add(key)
            associations[key].append(result)

    # Collector records can straddle two cuts. Preserve an admission even
    # if its JobCollected event is still absent in this particular stream.
    for stream, rows in streams.items():
        for row in rows:
            if row["version"] != 1 or row["kind"] != "JobAdmitted" or not row["source"].startswith("collector/"):
                continue
            pin = row["key"].removesuffix("/admitted")
            if not pin or pin == row["key"]:
                raise ValueError("invalid admission receipt key")
            name = row["data"]["job"]
            admissions.add((name, pin))
            _job(jobs, name).setdefault("admissions", []).append(dict(stream=stream, event=row["id"], receipt=pin))

    for (name, identity), keys in pins.items():
        # A retry may have another name. The same immutable job cannot
        # legitimately refer to two specifications or two registrations.
        if len(keys) > 1:
            entry = _job(jobs, name)
            refs = [row["ref"] for row in entry["specifications"] + entry["history"]]
            finding("job", name, "conflict", refs, entry["receipts"], "immutable " + identity,
                    "Verify the job specification, batch history and exact receipt bytes.")

    # A legacy receipt with no attempt ID can establish at least one
    # execution, but cannot prove an additional attempt for the same job.
    execution_counts = dict(admissions=len(admissions), executionRetries=len(retries),
                            executions=sum(max(1, len(ids - {None})) for ids in executions.values()))
    return jobs, pins, associations, execution_counts


def _link(observations, results, jobs, pins, associations, finding):
    actions = Counter()
    for call in observations:
        if call["route"] == "direct" and call.get("publication") != "unconfirmed":
            _job(jobs, call["job"])
        for row in call["rows"]:
            name = row["job"]
            entry = _job(jobs, name)
            if not row.get("disputed"):
                actions[row["action"]] += 1
            entry["requests"].append(_ref(row))
            key = job_events.request_key(name, row, batch_request=call["route"] == "batch")
            row["results"] = []
            if key[-1] is None:
                reason = "unpinned"
            elif pins[key[:2]] and pins[key[:2]] != {key}:
                reason = "conflict"
            else:
                for result in associations[key]:
                    if (row.get("disputed") or call["status"] in ("conflict", "ambiguous")
                            or (result["state"] == "conflict" and not result["refs"])):
                        continue
                    row["results"].append(result["receipt"])
                    result["requesters"].append(dict(_ref(row), action=row["action"], submission=call["event"],
                                                     turns=call["turns"]))
                continue
            finding("resolution", name, reason, [r["ref"] for r in entry["specifications"] + entry["history"]],
                    [_ref(row)], "returned work", "Verify the normalized specification or exact batch registration.")

    for result in results:
        # This is attribution of the original submission only. A matching
        # receipt does not establish which call caused a worker to run.
        writers = [r for r in result["requesters"] if r["action"] in ("write", "resubmit")]
        if len(writers) > 1 or any(len(r["turns"]) > 1 for r in writers):
            origin = "ambiguous"
        elif writers and writers[0]["turns"]:
            origin = "attributed"
        else:
            origin = "unknown"
        result["origin"] = origin
        if origin != "attributed":
            finding("origin", result["job"], origin, result["refs"], [_ref(r) for r in result["requesters"]],
                    "submitting turn" if writers else "originating write",
                    "Find a unique write with an explicit turn input. Reuse does not establish creation.")
    for name, entry in jobs.items():
        if not entry["requests"] and (entry["specifications"] or entry["history"]):
            finding("job", name, "unmatched", [r["ref"] for r in entry["specifications"] + entry["history"]],
                    [], "resolved submission", "Look for the physical submission. Files alone cannot identify it.")
        if not entry["receipts"]:
            finding("job", name, "pending", [r["ref"] for r in entry["specifications"]],
                    entry["requests"], "collector receipt", "Recheck an independent collection cut when available.")
    return actions


def reconcile(streams, native, on_gap):
    """Compare at explicit source cuts. Only a due record in a supplied stream can be missing.

    Native inputs are checked extracts. A call roster identifies physical attempts
    independently of durable files. History rows carry their returned work, and
    each result carries the normalized specification digest and raw receipt pin.
    """
    if type(native.get("exhaustive", False)) is not bool:
        raise ValueError("expected call roster completeness")
    observations, observed, findings = [], [], []
    invalid = defaultdict(list)

    def finding(unit, subject, reason, expected, seen, first, resolve):
        findings.append(dict(unit=unit, subject=subject, reason=reason, expected=expected, observed=seen,
                             firstMissing=first, resolve=resolve))

    for stream, rows in streams.items():
        calls, collected = _observed(stream, rows, on_gap, invalid)
        observations.extend(calls)
        observed.extend(collected)
    calls = _calls(native, observations, streams, invalid, finding)
    results = _results(native, observed, streams, finding)
    jobs, pins, associations, execution_counts = _work(streams, native, results, finding)
    actions = _link(observations, results, jobs, pins, associations, finding)
    exhaustive = native.get("exhaustive", False)
    counts = dict(knownCalls=len(calls), exhaustive=exhaustive, totalCalls=len(calls) if exhaustive else None,
                  matchedCalls=sum(c["state"] == "matched" for c in calls),
                  missingCalls=sum(c["state"] == "missing" for c in calls), observedCalls=len(observations),
                  recordedStarts=sum("start" in c and not c.get("startPrior") for c in observations),
                  unconfirmedSubmissions=sum(c.get("publication") == "unconfirmed" for c in observations),
                  directCalls=sum(c["route"] == "direct" for c in observations),
                  batchCalls=sum(c["route"] == "batch" for c in observations),
                  unresolvedCalls=sum(not c["rows"] or c.get("publication") in ("partial", "conflict")
                                      for c in observations),
                  unresolvedAttribution=sum(len(c["turns"]) != 1 for c in observations),
                  resolutions=sum(len(c["rows"]) for c in observations),
                  batchRows=sum(c.get("distinctRows", 0) for c in observations),
                  writes=actions["write"], reuse=actions["reuse"], resubmissions=actions["resubmit"],
                  repairs=actions["repair"], mapOnly=actions["map-only"], jobs=len(jobs), results=len(results),
                  verifiedJobs=sum(bool(j["specifications"]) for j in jobs.values()),
                  verifiedResults=sum(bool(r["refs"]) for r in results),
                  observedResults=sum(bool(r["observed"]) for r in results),
                  resultsWithoutRequester=sum(not r["requesters"] for r in results),
                  batchHistoryRows=len(native.get("history", [])), **execution_counts)
    return dict(counts=counts, calls=calls, observations=observations, jobs=list(jobs.values()),
                results=results, findings=findings)
