"""Read reviewed local records into the private ITL journal. No queue or delivery calls."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / "engine/python"), str(ROOT / "jobs")]
from itl_events import Events, OccurrenceConflict, event, identity
import job_events
import job_input_events


_KEY_ENCODE = json.JSONEncoder(sort_keys=True, separators=(",", ":")).encode


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def key(*parts):
    return digest(_KEY_ENCODE(parts).encode())


def fields(row, names):
    return {name: row[name] for name in names.split() if name in row}


class Group:
    """Return the future handle now, commit related records under one lock."""

    def __init__(self, history):
        self.history = history
        self.rows = []

    def add(self, source, position, kind, data, *inputs, at=None):
        ids = list(dict.fromkeys(i for i in inputs if i is not None))
        self.rows.append(event(source, position, kind, data, inputs=ids, occurred=at))
        return identity(source, position)

    def flush(self):
        if not self.rows:
            return []
        ids = self.history.append(self.rows)
        self.rows.clear()
        return ids

    def flush_scan(self, *, closing=1):
        """Finish a validated scan with its progress and optional receipt together."""
        if not 1 <= closing <= len(self.rows):
            raise ValueError("missing scan completion")
        added = self.history.append_batches(self.rows[:-closing], final=self.rows[-closing:])
        self.rows.clear()
        return added


def merge(group, observation):
    from writer_ledger import fact_document
    from merge_provider import digest as merge_digest
    e = observation
    if (e["kind"] != "MergeObserved" or e["schema"] != "itl-writer-event/v1" or
            e["aggregate"] != f'{e["repository"]}:{e["number"]}' or
            merge_digest([e["supersedes"], e["facts"]]) != e["cause"] or
            fact_document(e["repository"], e["kind"], e["aggregate"], e["cause"], {})["id"] != e["id"]):
        raise ValueError("invalid discovery identity")
    prior = e["supersedes"]
    origin = "discovery/" + e["repository"]
    facts = fields(e["facts"], "locator baseBranch head landing mergedAt upstreamUpdatedAt pin blocker")
    if facts.get("pin"):
        facts["pin"] = fields(facts["pin"], "before after method")
    if facts.get("blocker"):
        facts["blocker"] = fields(facts["blocker"], "stage reason retry")
    source = e["source"]
    names = "key sha256 responseSha256 at"
    refs = [fields(ref, names) for ref in source] if isinstance(source, list) else fields(source, names)
    return group.add(origin, e["id"], e["kind"],
                     dict(**fields(e, "repository number read supersedes"),
                          source=refs, **facts),
                     identity(origin, prior) if prior else None, at=e["at"])


def admission(group, record, text, selected, receipt):
    """A journal reservation alone is still pending. Only accept a matched finish."""
    import durable_brief
    import intake_events
    # Preserve the original API's decision timestamp on retries of those observations.
    return intake_events.confirmed(group, intake_events.reviewed(record, durable_brief.parse(text)),
                                   receipt, selected, at=record.get("time"))


class UnconfirmedResult(ValueError):
    """The selected client result cannot identify the receipt's stream."""


def import_capture(group, result, receipt, store, *, on_gap=None):
    """Declare a turn's reference to one verified main-stream version.

    The provider can resume a thread across many attempts. A matching thread
    alone says nothing about which turn the caller wanted to associate.
    """
    import capture_store
    import client_events
    session = receipt["session"]
    rows = group.history.read(sources=client_events.TURN_SOURCES)
    turns = client_events.turns(rows, on_gap=on_gap)
    turn = next((r for r in turns if (r["result"] or {}).get("event") == result), None)
    if not session or not turn or not turn.get("binding") or turn["thread"] != session:
        raise UnconfirmedResult("capture requires a result with a matching confirmed provider thread."
                                " Check the result event and binding in turns --json")
    main, = (c for c in receipt["cuts"] if c["stream"] == session)
    pin = main["cutId"]
    if not pin:
        raise ValueError("expected an exact capture ID")
    restored = store.restore(session, main["sha256"], pin, return_plain=False)
    if not restored:
        raise ValueError("sealed capture unavailable")
    cut, _ = restored
    if (cut["schema"] != capture_store.FORMAT or cut["stream"] != session
            or type(main["bytes"]) is not int or cut["bytes"] != main["bytes"] or not cut["segments"]):
        raise ValueError("expected a matching, nonempty main-stream capture")
    # Neither timing nor amount of work at re-seal identifies a version.
    ref = group.add("capture", pin, "SessionCaptured",
                    fields(cut, "session generation scanner policySelection sha256 bytes lines sourceEnd"))
    return group.add("capture", key(result, ref), "CaptureLinked", dict(basis="declared"), result, ref)


def job_result(group, output):
    """The same receipt adapter serves the collector and retained Java runs."""
    job = output.receipt["id"]
    root = None if getattr(output, "commit", None) else getattr(output, "root", None)
    for row in job_events.receipt_events(job, output.raw, root=root):
        group.rows.append(row)
        if row["kind"] == "ReadinessReported":
            import project_pr
            try:
                group.rows.extend(job_input_events.checked_outputs(row, output))
            except (OSError, project_pr.Problem):
                print(f"{job}: readiness output unavailable at its recorded digest", file=sys.stderr)
    return identity("collector/" + job, digest(output.raw))


class Java:
    """Observe a registration, individual collected attempts, or a retained review."""

    def __init__(self, root, directory, *, plan_only=False, revision=None):
        import project_evidence as evidence
        import project_plan
        import project_pr
        self.root, self.directory = Path(root), Path(directory)
        self.path = self.directory.relative_to(self.root).as_posix()
        self.pair = evidence.load(self.directory / "comparison.json")
        if self.directory != self.root / project_pr.folder(self.pair):
            raise ValueError("comparison belongs to another directory")
        self.force = project_plan.in_force(self.directory)
        self.plans = project_plan.kept_plans(self.directory)
        self.plan = evidence.registered_plan(self.directory, self.pair)
        current = (self.directory / "plan.json").read_bytes()
        if digest(current) != self.force["planSha256"] or json.loads(current) != self.plan:
            raise ValueError("plan changed during observation")
        self.plans[self.force["planSha256"]] = dict(plan=self.plan, revision=self.force["revision"])
        if revision is not None:
            if type(revision) is not int or not 1 <= revision <= self.force["revision"]:
                raise ValueError("missing retained plan revision")
            revisions = self.force["revisions"][:revision]
            pin = revisions[-1]["planSha256"]
            self.force = dict(self.force, revision=revision, revisions=revisions, planSha256=pin)
            self.plan = self.plans[pin]["plan"]
        self.handoff = None
        if not plan_only:
            handoff = (self.directory / "handoff.json").read_bytes()
            self.handoff, self.handoff_pin = json.loads(handoff), digest(handoff)
            if (self.handoff["url"] != self.pair["url"] or self.handoff["revisions"] != self.plan["revisions"]):
                raise ValueError("setup identifies a different comparison")
        self.source = "java/" + self.path
        self.claims = {}
        self.jobs = {}
        self.finite = {}

    def setup_available(self, group, pin, handoff):
        return group.add(self.source, pin, "SetupAvailable", fields(handoff, "url revisions lockSha256 setup"))

    def register(self, group):
        # A claim is about plan bytes. The handoff can arrive or change later.
        # A reversion to identical bytes is a distinct revision, not a second
        # claim or evidence that a worker chose one of those revisions.
        first = dict(planSha256=self.force["frozenSha256"], revision=0)
        self.claims.clear()
        self.registrations = []
        prior, previous = None, {}
        for revision in [first, *self.force["revisions"]]:
            pin = revision["planSha256"]
            names = []
            plan = self.plans[pin]["plan"]
            for claim in plan["claims"]:
                name = claim["id"]
                if (pin, name) not in self.claims:
                    details = fields(claim, "role statement domain method tasks control guard")
                    self.claims[pin, name] = group.add(self.source, key(pin, name), "ClaimRegistered",
                        dict(**details, claim=name, revision=revision["revision"], planSha256=pin,
                             case=self.path, revisions=self.plan["revisions"]), previous.get(name))
                names.append(self.claims[pin, name])
                previous[name] = self.claims[pin, name]
            info = fields(revision, "revision planSha256 by kinds registers afterEvidence evidenceSeen")
            prior = group.add(self.source, key("plan", revision["revision"], pin), "PlanRecorded",
                              dict(**info, url=self.pair["url"], case=self.path), prior, *names, at=revision.get("at"))
            self.registrations.append((revision["revision"], pin, prior))
            # An import can establish the declared obstacle, never that
            # anyone ran the check. Keep existing registration IDs intact.
            self.blocker = None
            if blocker := plan.get("blocker"):
                raw = blocker.encode() if isinstance(blocker, str) else json.dumps(blocker, sort_keys=True).encode()
                self.blocker = group.add(self.source, key("blocker", prior), "PlanBlockerRecorded",
                                         dict(planSha256=pin, firstBlockerSha256=digest(raw)), prior)
        self.registration = prior
        if self.handoff is not None:
            self.setup = self.setup_available(group, self.handoff_pin, self.handoff)
        return names

    def execution(self, group, job, *, attempt=None, pairs=None):
        """Read the collector's execution bytes even when no review exists yet."""
        import project_evidence as evidence
        import project_review
        output = evidence.JobOutput(self.root, job)
        if attempt and digest(output.raw) != attempt["receiptSha256"]:
            raise ValueError("review names different collected bytes")
        collected = self.jobs[job] = job_result(group, output)
        prefix = f"{self.path}/runs/{job}/"
        if prefix + "execution.json" not in output.outputs:
            if not attempt:
                raise ValueError("no collected execution for this case and job")
            return {}, group.add(self.source, key(self.review_pin, job), "ExecutionUnavailable",
                                   fields(attempt, "job state blocker receiptSha256"), collected)
        execution = output.output(prefix + "execution.json")
        raw, execution_pin = json.loads(execution), digest(execution)
        pin = raw["planSha256"]
        if (raw["schema"] != "project-execution/v1" or raw["job"] != job or
                raw["revisions"] != self.plan["revisions"] or raw["url"] != self.pair["url"]):
            raise ValueError("unbound checker output")
        data = dict(job=job, planSha256=pin, handoffSha256=raw["handoffSha256"],
                    executionSha256=execution_pin, count=len(raw["rows"]))
        if pin not in self.plans or raw["handoffSha256"] != self.handoff_pin:
            # A first stop can occupy the review's blocker field in place
            # of a previousRegistration marker. No rows can support a claim.
            prior_stop = (attempt and pin not in self.plans and raw["handoffSha256"] == self.handoff_pin
                          and output.receipt["status"] == attempt.get("status") == "failed"
                          and raw["rows"] == [] and raw.get("blocker") and raw["blocker"] == attempt.get("blocker"))
            if not (prior_stop or (attempt and attempt.get("previousRegistration"))):
                # An operational blocker can also occupy the earlier-plan
                # marker on a fulfilled job. Require the exact plan at its
                # collector revision before recording it as a separate attempt.
                from reassessment_events import pinned
                path = self.path + "/plan.json"
                if not (attempt and attempt.get("operationalStops") and pin not in self.plans
                        and raw["handoffSha256"] == self.handoff_pin
                        and digest(pinned(self.root, output.receipt["sourceCommit"], [path])[path]) == pin):
                    raise ValueError("execution needs its original registered plan and setup")
            # Some early comparisons predate kept plans. Never attach them
            # to the current claims or use them to qualify the current side.
            group.add(self.source, key("earlier", job, execution_pin), "EarlierExecution", data, collected)
            return {}, None
        fulfilled = (output.receipt["status"] == "passed" and
                     (output.receipt.get("fulfillment") or {}).get("state") == "fulfilled")
        recorded = group.add(self.source, key("execution", job, execution_pin), "ExecutionRecorded",
                             dict(**data, fulfilled=fulfilled), collected, self.setup)
        current = pin == self.force["planSha256"] and fulfilled and not (attempt and attempt.get("previousRegistration"))
        if current and pairs is not None:
            from attempt_events import original_observations, check_finite
            from claim_events import paired_outputs
            cited = {(c["id"], s): a for c in self.report["claims"] for s, a in c["sides"].items()
                     if isinstance(a, dict) and a.get("receipt") == f"runs/{job}/observations.json"}
            if cited or job in pairs:
                observations = original_observations(output, prefix, raw)
                check_finite(self, output, raw, observations, cited)
                if job in pairs:
                    pairs[job] = paired_outputs(self, output, raw, observations)
        reuse = None
        if fulfilled and ((raw.get("measurement") or {}).get("reused") or (attempt and attempt.get("reusedObservations"))):
            from attempt_events import measurement
            reuse = measurement(group, self, output, raw, recorded, attempt)
        blocked = {}
        if current and attempt and (raw.get("roleAdmission") or {}).get("blocked"):
            from project_environment import execution_admission
            blocked = execution_admission(self.root, self.pair, self.plan, self.handoff, raw)["blocked"]
        support = {}
        for index, row in enumerate(raw["rows"]):
            name, side = row["claim"], row["side"]
            if side not in ("parent", "fix") or (pin, name) not in self.claims:
                raise ValueError("unregistered claim or comparison side")
            registered = self.claims[pin, name]
            detail = fields(row, "claim side kind task guard execution receipt")
            kind = "WorkerOutput"
            expected = row.get("receipt")
            qualified = None
            if row["kind"] == "finite":
                expected = f"runs/{job}/observations.json"
            if row["kind"] == "target" and fulfilled:
                plan = self.plans[pin]["plan"]
                # verify_target reads applied files. Require the same bytes
                # the collector pinned before trusting the applied bundle.
                for path in output.outputs:
                    if path.startswith(prefix + "receipts/" + row["task"] + "/"):
                        if evidence.within(self.root, path).read_bytes() != output.output(path):
                            raise ValueError("applied target differs from the collected bundle")
                if prefix + row["receipt"] not in output.outputs:
                    raise ValueError("missing collected target receipt")
                answer = project_review.verify_target(self.directory, row, plan, self.handoff, job)
                expected, qualified = answer["receipt"], answer
                detail.update(fields(answer, "checkedEntry bounds assume assert engine"))
                kind = "CheckerExecuted"
            if row["kind"] == "caller-target" and fulfilled:
                from claim_events import caller_receipt
                expected, qualified = caller_receipt(output, self.path, row, raw)
            if row["kind"] == "qualified-formal" and current and attempt and name not in blocked:
                from claim_events import selector_receipt
                qualified = selector_receipt(self, output, row, raw, attempt)
            ref = group.add(self.source, key(job, execution_pin, index), kind,
                            dict(**detail, job=job, planSha256=pin,
                                 executionSha256=execution_pin, position=index),
                            registered, collected, recorded, reuse if row["kind"] == "finite" else None)
            if current:
                if name in blocked:
                    path = f"runs/{job}/execution.json"
                    withheld = dict(row, admissionReceipt=path, conclusion="withheld at admission")
                    support.setdefault((name, side, path), []).append((ref, withheld))
                else:
                    support.setdefault((name, side, expected), []).append((ref, qualified))
        return support, None

    def read_review(self, pinned_review=None):
        review = pinned_review if pinned_review is not None else (self.directory / "review.json").read_bytes()
        report, review_pin = json.loads(review), digest(review)
        self.review_pin = review_pin
        self.report = report
        pin = self.force["planSha256"]
        if (report["url"] != self.pair["url"] or report["revisions"] != self.plan["revisions"]
                or report.get("assessment") != self.pair.get("assessment")
                or (self.pair.get("mergeIntake") and not report.get("planSha256"))
                or report.get("planSha256", pin) != pin):
            raise ValueError("review belongs to another plan")

    def collect(self, group, *, pinned_review=None):
        from claim_events import paired_review, qualification, selector_qualification
        self.read_review(pinned_review)
        self.finite.clear()
        self.jobs.clear()
        report, review_pin, pin = self.report, self.review_pin, self.force["planSha256"]
        if self.plan.get("route", {}).get("kind") == "reviewed-evidence":
            from reassessment_events import reassess
            return reassess(group, self)
        if len({c["id"] for c in report["claims"]}) != len(report["claims"]):
            raise ValueError("duplicate reviewed claim")
        support = {}
        pairs = {claim["paired"]["job"]: None for claim in report["claims"] if "paired" in claim}
        retained = None
        if self.plan.get("retainedAttempt") or report.get("firstReceiptPublication"):
            from attempt_events import retained_attempt
            support, retained = retained_attempt(group, self)
        else:
            for attempt in report["attempts"]:
                job = attempt["job"]
                if not attempt.get("receiptSha256"):
                    group.add(self.source, key(review_pin, job), "AttemptPending",
                              fields(attempt, "job state blocker"))
                    continue
                rows, _ = self.execution(group, job, attempt=attempt, pairs=pairs)
                for match, attempts in rows.items():
                    support.setdefault(match, []).extend(attempts)
        conclusions = []
        for claim in report["claims"]:
            name = claim["id"]
            for side, answer in claim["sides"].items():
                if side not in ("parent", "fix") or (pin, name) not in self.claims:
                    raise ValueError("review names an unregistered claim or comparison side")
                if not isinstance(answer, dict) or "conclusion" not in answer:
                    raise ValueError("review has no individual side conclusions. Use --plan-only for its registration")
                receipt = answer.get("receipt")
                matches = support.get((name, side, receipt), [])
                refs = [ref for ref, _ in matches]
                if answer.get("admissionReceipt") or answer["conclusion"] == "withheld at admission":
                    from attempt_events import withheld
                    refs = withheld(group, self, name, side, answer, support)
                elif answer["conclusion"] != "open" and not matches:
                    raise ValueError("missing worker evidence for reviewed claim and side")
                if receipt and not matches:
                    raise ValueError("review references a different receipt")
                # An older publisher preserved the raw worker row with
                # conclusion=open. Only the exact fallback shape is eligible
                # for a separate recheck. Never upgrade the published verdict.
                ungraded = (len(matches) == 1 and "selectorQualification" in (matches[0][1] or {})
                            and answer == dict(claim=name, side=side, kind="qualified-formal",
                                               receipt=receipt, conclusion="open"))
                for _, checked in matches:
                    if checked and not ungraded and fields(checked, "kind conclusion checkedEntry bounds assume assert") != fields(
                            answer, "kind conclusion checkedEntry bounds assume assert"):
                        raise ValueError("retained review disagrees with the qualified target")
                if answer.get("kind") == "complete finite original JVM":
                    from attempt_events import selectors
                    refs.append(selectors(group, self, name, side, answer, support))
                selector = ("selectorQualification" in answer or
                            any(checked and "selectorQualification" in checked for _, checked in matches))
                if selector and not ungraded:
                    refs.append(selector_qualification(group, self, name, side, answer, matches))
                elif "targetQualification" in answer:
                    refs.append(qualification(group, self, name, side, answer, refs, support))
                elif answer.get("formalConclusion") not in (None, "open"):
                    raise ValueError("formal caller conclusion needs its separate qualification")
                if retained:
                    refs.append(retained)
                # An open side can carry the claim's own reason. Pending
                # jobs and unavailable executions describe the whole review.
                detail = fields(answer, "kind conclusion formalConclusion checkerBlocker blocker checkedEntry bounds assume assert receipt")
                if selector and not ungraded:
                    detail["selectorQualificationSha256"] = key(answer["selectorQualification"])
                conclusions.append(group.add(self.source, key(review_pin, name, side), "ClaimReviewed",
                    dict(**detail, claim=name, side=side, planSha256=pin, reviewSha256=review_pin),
                    self.claims[pin, name], *refs))
                if ungraded:
                    worker, checked = matches[0]
                    group.add(self.source, key("recheck", conclusions[-1]), "SelectorRechecked",
                              dict(claim=name, side=side, reviewSha256=review_pin, planSha256=pin,
                                   reconstructed=checked["formalConclusion"], qualificationSha256=key(checked)),
                              conclusions[-1], worker)
            if "paired" in claim:
                conclusions.append(paired_review(group, self, name, claim["paired"], pairs, support))
        return conclusions


def report_gap(row):
    """Keep partial results machine-readable and diagnostics free of payloads."""
    print("ITL history gap · skipped", row["id"], row["source"], row["kind"], file=sys.stderr)


def checked_link(row, read, *args, on_gap):
    """Validate a whole supplemental link before attaching any part of it."""
    try:
        return read(row, *args)
    except (KeyError, TypeError, ValueError, AttributeError, IndexError):
        if on_gap is None:
            raise
    on_gap(row)
    return None


def describe(rows):
    for row in rows:
        data = row["data"]
        payload = data.get("payload") if row["source"].startswith("writer/") else data
        if not isinstance(payload, dict):
            payload = {}
        visible = fields(payload, "name run phase invocation number landing case job count claim side kind conclusion formalConclusion checkerBlocker stoppedAt state handler status after aggregate generation destination")
        if (row["source"].startswith("agent-client/") and row["kind"] in ("ToolStarted", "ToolFinished")
                and not isinstance(visible.get("status"), str)):
            visible.pop("status", None)
        if row["source"] in ("merge-rounds", "merge-intake", "rounds", "round-results"):
            visible.update(fields(data, "parent round position slot merge entry sealSha256"))
        if row["kind"] == "ClaimReassessed" and row["source"].startswith("java/"):
            visible.update(fields(payload, "verdict subject formal"))
        if row["source"] == "intake" and row["kind"] == "BriefAdmitted":
            visible.update(settings=data["settings"], origins=data["origins"])
        if row["source"] in ("jobs/batch", "jobs/direct") and row["kind"] == "JobResolved":
            returned = data.get("returned")
            if (isinstance(returned, dict) and isinstance(returned.get("job"), str)
                    and isinstance(data.get("file_action"), str)):
                visible.update(job=returned["job"], action=data["file_action"])
        if row["source"] == "writer-progress" and row["kind"] == "DeliveriesObserved":
            if row["version"] == 1:
                visible["outstanding"] = [d["consumer"] for d in data["deliveries"] if d["state"] != "done"]
            elif row["version"] == 2:
                visible.update(fields(data, "through events deliveryCount"))
        print(row["offset"], row["id"], row["kind"], json.dumps(visible, ensure_ascii=True))
        if row["inputs"]:
            print("   from", *row["inputs"])


def job_activity(rows, job=None, *, evidence=True, plans=True, on_gap=None):
    """Follow explicit context inputs in both directions at the same journal cut.

    Supply on_gap(row) for a partial display. A link used in multiple
    projections is still just one unreadable observation.
    """
    import client_events
    rejected = set()

    def job_gap(row):
        if row["kind"] != "JobResolved":
            rejected.add(row["id"])
        on_gap(row)

    groups = job_events.progress(rows, job, on_gap=job_gap if on_gap is not None else None)
    # A malformed submission cannot identify work performed by a client.
    visible = (r for r in rows if r["id"] not in rejected) if rejected else rows
    turns = client_events.turns(visible, on_gap=on_gap)
    checked = None
    if evidence:
        import job_evidence
        checked = job_evidence.connect(rows, groups, on_gap=on_gap)
    linked = {}
    for turn in turns:
        turn["jobs"] = []
        for ref in turn["submissions"]:
            linked.setdefault(ref, []).append(turn)
    resolutions = {}
    for group in groups:
        outcomes = {r["event"]: fields(r, "event status attempt") for r in group["results"]}
        for request in group["requests"]:
            contexts = linked.get(request["submission"], [])
            request["turns"] = [fields(t, "client session invocation launch selection supplied run phase legBinding")
                                for t in contexts]
            if contexts:
                detail = fields(request, "submission request attempt event action batch row run storedRun mapAdvanced requested supersedes")
                detail.update(job=group["job"], results=[outcomes[i] for i in request["results"]])
                resolutions[request["event"]] = detail
    # A reused job can precede the entire batch in the journal. Present this
    # submission's rows in resolution order, independently of job grouping.
    for row in rows:
        if detail := resolutions.get(row["id"]):
            for turn in linked[detail["submission"]]:
                turn["jobs"].append(detail)
    if plans and job is None and turns:
        import claim_events
        claim_events.connect_turns(rows, turns, on_gap=on_gap, evidence=checked)
    return turns, groups


def describe_pins(pins, label):
    for pin in pins:
        print("    ", label, pin["job"], "at", pin["canonicalCommit"])
        print("      receipt", pin["receiptSha256"], "→", pin["result"] or "no matching receipt")


def describe_jobs(groups, *, detailed=False):
    import job_evidence
    for group in groups:
        print(group["job"])
        for refusal in group.get("refusals", []):
            print("  admission", refusal["state"], refusal["reason"], "at", refusal["sourceCommit"],
                  "by runner", refusal["runner"][:12])
        for request in group["requests"]:
            row = f' batch {request["batch"]} row {request["row"]}' if request["row"] else ""
            print(f'  {request["action"]}{row}  request {json.dumps(request["request"])}  attempt {request["attempt"]}')
            print("    submission", request["submission"], "declared run", json.dumps(request["run"]))
            if "storedRun" in request:
                print("    stored run", json.dumps(request["storedRun"]))
            if "agentSession" in request:
                print("    submitted by agent session", request["agentSession"])
            if request["supersedes"]:
                print("    supersedes", request["supersedes"])
            if "mapAdvanced" in request:
                print("    batch row advanced" if request["mapAdvanced"] else "    batch row unchanged")
            if request["requested"] and request["requested"]["job"] != group["job"]:
                print("    requested", request["requested"]["job"], "· returned", group["job"])
            if request["inputs"]:
                print("    inputs", *request["inputs"])
            describe_pins(request.get("requestedResultInputs", []), "requested")
            for turn in request["turns"]:
                print("    linked session", turn["session"], turn.get("client", "legacy"), "invocation", turn["invocation"] or "unconfirmed")
                if turn.get("legBinding"):
                    print("      controller run", json.dumps(turn["run"]), "binding", turn["legBinding"])
            print("    resolved", request["event"], "→", " ".join(request["results"]) or "no matching receipt")
        if not group["requests"]:
            print("  no recorded request")
        for finish in group.get("runnerFinishes", []):
            receipts = " ".join(finish.get("receipts", ())) or "no matched collector receipt"
            print("  runner", finish["attempt"], finish["status"], "·", receipts)
        for result in group["results"]:
            attempt = result["attempt"].get("id", "unknown")
            print(f'  {result["status"]}  execution {attempt}  result {result["event"]}')
            job_evidence.describe(result, detailed=detailed)
            if result["supersedes"]:
                print("    supersedes", result["supersedes"])
            if retry := result.get("retryRegistration"):
                print("    batch", retry["batch"], "row", retry["row"], "retry added source", retry["revision"])
                print("      registered work", retry["registeredWork"])
                print("      specified work", retry["specifiedWork"])
            for need in result["needs"]:
                print("    prerequisite", json.dumps(need, sort_keys=True))
            if "inputEvent" in result:
                print("    recorded inputs", result["inputEvent"])
                describe_pins(result["resultInputs"], "exported" if result["resultInputsExported"] else "export unknown")
                for bundle in result["readiness"]:
                    print("    prepared", bundle["key"], "bundle", bundle["bundleDigest"])
                    print("      resolver", bundle["job"] or "unknown", "→",
                          " ".join(m["result"] for m in bundle["matches"]) or "no matching bundle")
            for operation in result.get("resolutions", []):
                print("    resolution", operation["key"], operation["verdict"], operation["bundleDigest"] or "")
                if output := operation.get("output"):
                    print("      verified output", output["bundleDigest"], "→", output["event"])
            for consumer in result.get("consumers", []):
                how = "prepared bundle" if "key" in consumer else "exported" if consumer["exported"] else "selected"
                print("    ", how, "for", consumer["job"], "→", consumer["result"])
            for field in ("admittedAt", "startedAt", "finishedAt", "collectedAt"):
                if result[field]:
                    print("   ", field, result[field])


def report_filters(action):
    """Keep selection with the projector. Open-ended traces and joined evidence need all sources."""
    if action == "briefs":
        import intake_events
        return intake_events.BRIEF_EVENTS
    if action == "rounds":
        import round_events
        return round_events.ROUND_EVENTS
    if action == "releases":
        import writer_events
        return writer_events.RELEASE_EVENTS
    return {}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--itl", default="itl")
    sub = parser.add_subparsers(dest="action", required=True)
    show = sub.add_parser("show")
    show.add_argument("--from", dest="focus")
    show.add_argument("--offline", type=Path)
    show.add_argument("--at", metavar="HEAD", help="trace only through this journal revision")
    legs = sub.add_parser("legs", help="follow writer requests to controller receipts and linked client attempts")
    legs.add_argument("run", nargs="?")
    turns = sub.add_parser("turns", help="follow the recorded client attempts of a factory session")
    turns.add_argument("session", nargs="?")
    turns.add_argument("--commit", metavar="REV", help="attempts under active invocation links to one commit")
    turns.add_argument("--invocation", metavar="ID", help="select only attempts inside this local itl run")
    capture = sub.add_parser("import-capture", help="link a verified main-stream cut to a bound client turn")
    capture.add_argument("result", help="result event ID from turns")
    capture.add_argument("--receipt", type=Path, required=True, help="saved writer capture JSON")
    capture.add_argument("--store", type=Path, required=True, help="matching private copy of trace-cuts")
    jobs = sub.add_parser("jobs", help="match requests to results, worker observations and accepted reviews")
    jobs.add_argument("job", nargs="?")
    collect = sub.add_parser("import-job", help="record an existing collected receipt in this worktree")
    collect.add_argument("job")
    collect.add_argument("--root", type=Path, default=Path.cwd(), metavar="CHECKOUT",
                         help="read the receipt from this checkout and record in the current worktree")
    intake = sub.add_parser("import-brief", help="read one accepted definition and its committed decisions")
    intake.add_argument("name")
    intake.add_argument("--root", type=Path, default=ROOT)
    source = intake.add_mutually_exclusive_group(required=True)
    source.add_argument("--rev", help="full commit containing the decision and any recorded starts")
    source.add_argument("--receipt", type=Path, help="saved JSON from confirmed intake, with the admission commit")
    briefs = sub.add_parser("briefs", help="show decisions, confirmations and phase starts by definition")
    briefs.add_argument("name", nargs="?")
    releases = sub.add_parser("releases", help="distinguish disclosure decisions, selections and delivery receipts")
    submissions = sub.add_parser("submissions", help="follow submission attempts to landings, receipts and reviews")
    submissions.add_argument("submission", nargs="?")
    writer = sub.add_parser("import-writer")
    writer.add_argument("folder", type=Path)
    discovery = sub.add_parser("import-discovery", help="read a pinned merge discovery export")
    discovery.add_argument("folder", type=Path)
    discovery.add_argument("--digest", required=True, help="expected snapshotDigest")
    wave = sub.add_parser("import-round", help="read a declared merge round and any memberships and seal")
    wave.add_argument("parent")
    wave.add_argument("round")
    wave.add_argument("--root", type=Path, default=ROOT)
    wave.add_argument("--runs", action="store_true", help="check the sealed runs against retained assembly records")
    rounds = sub.add_parser("rounds", help="follow selected merges to their admissions and sealed outcomes")
    rounds.add_argument("parent", nargs="?")
    rounds.add_argument("round", nargs="?")
    java = sub.add_parser("import-java")
    java.add_argument("case", type=Path)
    stage = java.add_mutually_exclusive_group()
    stage.add_argument("--plan-only", action="store_true", help="read registrations without setup, jobs or review")
    stage.add_argument("--job", action="append", help="add the named collected execution without a review (repeatable)")
    java.add_argument("--workflow", action="store_true",
                      help="link the admitted merge to the plan, including phase decisions on a full review")
    java.add_argument("--history-rev", help="search this local commit and ancestors for an earlier launch handoff")
    claims = sub.add_parser("claims", help="follow registrations, attempts and reviewed sides by plan")
    claims.add_argument("claim", nargs="?")
    cases = sub.add_parser("cases", help="show retained assessments with their discovery and launch evidence")
    for report in (briefs, rounds, turns, legs, releases, submissions, cases, claims, jobs):
        report.add_argument("--at", metavar="HEAD", help="rebuild through this exact journal revision")
        report.add_argument("--offline", type=Path)
        report.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if args.itl == "":
        parser.error("--itl must not be empty")
    history = Events(executable=args.itl)
    links = None
    if hasattr(args, "at"):
        at = args.at
        try:
            if args.action == "turns" and args.commit is not None:
                # Resolve the revision and assertions first, then read the
                # full projection at that exact head, even on a live store.
                commit = history.contributions(args.commit, offline=args.offline, at=at)
                at = commit["head"]
                # A whole-session assertion can cover later activity.
                # Only an explicit start identifies a bounded step.
                links = {a["invocation"]: dict(commit=commit["commit"], head=at,
                         assertion=a["id"], session=a["session"]) for a in commit["assertions"]
                         if a["scope"] == "invocation" and a["withdrawn_by"] is None}
                if not links or not at:
                    parser.error("no active invocation links for this commit. See itl why for whole sessions")
            rows = history.read(offline=args.offline, at=at, focus=getattr(args, "focus", None),
                                **report_filters(args.action))
        except ValueError as exc:
            parser.error(str(exc))
    if args.action == "show":
        return describe(rows)
    if args.action == "briefs":
        import intake_events
        reports = intake_events.briefs(rows, on_gap=report_gap)
        if args.name:
            reports = [r for r in reports if r["name"] == args.name]
            if not reports:
                parser.error("no recorded decision for this brief")
        return print(json.dumps(reports)) if args.json else intake_events.describe(reports)
    if args.action in ("turns", "legs", "jobs"):
        try:
            turns, groups = job_activity(rows, getattr(args, "job", None), evidence=args.action == "jobs",
                                         plans=args.action == "legs" and not args.run, on_gap=report_gap)
        except (KeyError, TypeError, ValueError, AttributeError, IndexError):
            parser.error("inconsistent client, plan or job observations")
    if args.action == "legs":
        import run_events
        try:
            reports = run_events.legs(rows, turns, on_gap=report_gap)
        except ValueError as exc:
            parser.error(str(exc))
        if args.run:
            reports = [r for r in reports if r["run"] == args.run]
            if not reports:
                parser.error("no recorded controller request for run")
            # Resolve plans only after the controller has verified each
            # turn's binding. A run name on a selection is insufficient.
            import claim_events
            try:
                claim_events.connect_turns(rows, [t for leg in reports for t in leg["turns"]], on_gap=report_gap)
            except (KeyError, TypeError, ValueError, AttributeError, IndexError):
                parser.error("inconsistent plan observations for controller leg")
        return print(json.dumps(reports)) if args.json else run_events.describe(reports)
    if args.action == "turns":
        import client_events
        import claim_events
        reports = turns
        if args.session is not None:
            reports = [r for r in reports if r["session"] == args.session]
            if not reports:
                parser.error("no recorded client turn for session")
        if args.invocation is not None:
            reports = [r for r in reports if r["invocation"] == args.invocation]
            if not reports:
                parser.error("no matching client turn for invocation")
        if links is not None:
            reports = [dict(r, contribution=links[r["invocation"]]) for r in reports if r["invocation"] in links]
            if not reports:
                parser.error("no matching client turn for the linked invocations")
        try:
            claim_events.connect_turns(rows, reports, on_gap=report_gap)
        except (KeyError, TypeError, ValueError, AttributeError, IndexError):
            parser.error("inconsistent plan observations for client turn")
        return print(json.dumps(reports)) if args.json else client_events.describe(reports)
    if args.action == "releases":
        import writer_events
        try:
            reports = writer_events.releases(rows)
        except (KeyError, TypeError, ValueError, AttributeError):
            parser.error("inconsistent disclosure decisions, selections or receipts")
        return print(json.dumps(reports)) if args.json else writer_events.describe_releases(reports)
    if args.action == "submissions":
        import writer_events
        try:
            reports = writer_events.submissions(rows, on_gap=report_gap)
        except (KeyError, TypeError, AttributeError, ValueError):
            parser.error("inconsistent submission or review observations")
        if args.submission:
            reports = [r for r in reports if r["submission"] == args.submission]
            if not reports:
                parser.error("no recorded attempt for submission")
        return print(json.dumps(reports)) if args.json else writer_events.describe_submissions(reports)
    if args.action == "rounds":
        import round_events
        try:
            reports = [r for r in round_events.reports(rows, on_gap=report_gap) if (not args.parent or r["parent"] == args.parent)
                       and (not args.round or r["round"] == args.round)]
        except (KeyError, TypeError, AttributeError, IndexError, ValueError):
            parser.error("inconsistent round observations")
        return print(json.dumps(reports)) if args.json else round_events.describe(reports)
    if args.action == "cases":
        import workflow_events
        reports = workflow_events.cases(rows)
        return print(json.dumps(reports)) if args.json else workflow_events.describe(reports)
    if args.action == "claims":
        import claim_events
        try:
            reports = claim_events.claims(rows, args.claim, on_gap=report_gap)
        except (KeyError, TypeError, AttributeError, IndexError, ValueError):
            parser.error("inconsistent claim observations")
        if args.claim and not reports:
            parser.error("no recorded registration for this claim")
        return print(json.dumps(reports)) if args.json else claim_events.describe(reports)
    if args.action == "jobs":
        if args.job and not groups:
            parser.error("no recorded request or result for job")
        return print(json.dumps(groups)) if args.json else describe_jobs(groups, detailed=bool(args.job))
    try:
        return _record(parser, args, history)
    except OccurrenceConflict as exc:
        parser.exit(5, f"{args.action} stopped at conflicting occurrence {exc.ident}. "
                       "This group was refused. Check the incoming keys.\n"
                       f"To check for a stored event, run itl events inspect {exc.ident}\n")


def _record(parser, args, history):
    group = Group(history)
    if args.action == "import-round":
        import round_events
        from merge_provider import Unavailable
        try:
            wave = round_events.Wave(args.root.resolve(), args.parent, args.round)
            declared = wave.observe(group, runs=args.runs)
        except round_events.SourceUnavailable as exc:
            parser.error(str(exc))
        except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, Unavailable):
            parser.error("cannot verify the merge declaration, discovery inputs, memberships or results"
                         + (". For --runs include the seal and matching assembly receipts" if args.runs else ""))
        print(len(group.flush()), "new observations, round", declared)
        return
    if args.action == "import-discovery":
        import discovery_events
        try:
            cut = discovery_events.restore(group, args.folder, args.digest)
        except discovery_events.HistoryError as exc:
            parser.error(f"cannot check discovery history: {exc}")
        except (OSError, KeyError, TypeError, AttributeError, ValueError):
            parser.error("cannot verify the discovery export, digest and ordered receipts")
        try:
            added = group.flush_scan(closing=2)
        except OccurrenceConflict:
            raise
        except (OSError, ValueError) as exc:
            parser.error(f"cannot record discovery export: {exc}")
        print(len(added), "new observations, discovery cut", cut)
        return
    if args.action == "import-capture":
        from capture_store import CaptureStore
        try:
            import_capture(group, args.result, json.loads(args.receipt.read_bytes()), CaptureStore(args.store),
                           on_gap=report_gap)
        except UnconfirmedResult as exc:
            parser.error(str(exc))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            parser.error("cannot verify the result binding, main-stream receipt and sealed capture")
    elif args.action == "import-job":
        import project_evidence
        try:
            job_result(group, project_evidence.JobOutput(args.root, args.job))
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            parser.error("cannot verify the collector receipt, specification and job input identities. "
                         "Use --root CHECKOUT if the receipt is in another checkout")
        print(len(job_events.append_collection(history, group.rows)), "new observations")
        return
    elif args.action == "import-brief":
        import intake_events
        import queue_settings
        import subprocess
        try:
            if args.receipt:
                intake_events.restore(group, args.root, args.name, json.loads(args.receipt.read_bytes()))
            else:
                intake_events.observe(group, intake_events.local_tree(args.root, args.rev), args.name)
        except (OSError, subprocess.CalledProcessError, queue_settings.Problem, ValueError, KeyError, TypeError, AttributeError):
            parser.error("cannot verify the reviewed definition, decision and selected receipt or history at this commit")
    elif args.action == "import-writer":
        import writer_events
        records = json.loads((args.folder / "events.json").read_bytes())
        deliveries = json.loads((args.folder / "deliveries.json").read_bytes())
        cut = writer_events.snapshot(group, records, deliveries,
                                     links=writer_events.read_evidence_links(history, records, deliveries))
        print(len(writer_events.flush_scan(group)), "new observations, writer cut", cut)
        return
    else:
        tree = None
        if args.history_rev is not None:
            import re
            import subprocess
            from loop_review.pinned import LocalTree
            if not args.workflow or args.job or args.plan_only or not re.fullmatch("[0-9a-f]{40}", args.history_rev):
                parser.error("--history-rev requires a full --workflow review and a full Git commit ID")
            try:
                tree = LocalTree(ROOT, args.history_rev)
            except subprocess.CalledProcessError:
                parser.error("local history revision unavailable")
        import claim_events
        from merge_provider import Unavailable
        group = claim_events.JavaGroup(history)
        try:
            case = Java(ROOT, args.case.resolve(), plan_only=args.plan_only)
            if args.workflow and not (args.job or args.plan_only):
                import workflow_events
                workflow_events.observe(group, case, tree=tree)
            else:
                case.register(group)
                if args.workflow:
                    import workflow_events
                    workflow_events.intake(group, case)
                if args.job:
                    for job in dict.fromkeys(args.job):
                        case.execution(group, job)
                elif not args.plan_only:
                    case.collect(group)
        except Unavailable:
            parser.error("cannot verify the recorded merge inputs")
        except (KeyError, TypeError, AttributeError):
            parser.error("unsupported project record. Use --plan-only for a registered Java plan")
        except FileNotFoundError as exc:
            parser.error(f"missing {Path(exc.filename).name}. Use --plan-only before setup or --job JOB before review")
        except ValueError as exc:
            parser.error(str(exc))
    print(len(group.flush()), "new observations")


if __name__ == "__main__":
    main()

