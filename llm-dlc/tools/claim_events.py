"""Java registration, execution and review projections. No checker or publisher runs here."""
import json
import os
from pathlib import Path
import sys

from factory_events import Events, Group, Java, digest, fields, identity, key
import factory_launch
import job_events
from itl_events import OccurrenceConflict
from attempt_events import admission_key, measurement_key, population_key, population_view

PLAN_ACTIONS = ("PlanChecked", "PlanCheckBlocked", "PlanRevisionApplied")


class JavaGroup(Group):
    """Preserve the original inputs on retries of pre-registration imports."""

    def flush(self):
        try:
            return super().flush()
        except OccurrenceConflict:
            rows = job_events.keep_request_inputs(self.history, self.rows)
            revised = _keep_claim_inputs(self.history, rows)
            if revised == self.rows:
                raise
            # The writer still checks the complete batch, including every
            # job and review digest. Leave our proposal intact on failure.
            added = self.history.append(revised)
            self.rows.clear()
            return added


def _keep_claim_inputs(history, rows):
    candidates = {identity(row["source"], row["key"]): row for row in rows
                  if row["source"].startswith("java/") and row["version"] == 1
                  and row["kind"] in ("ClaimRegistered", "CheckerExecuted", "WorkerOutput", "ClaimReviewed")}
    if not candidates:
        return rows
    prior = history.lookup(candidates)
    # Even a plan-only retry can refer to a handoff no longer in this import.
    setups = {old["inputs"][0] for ref, old in prior.items()
              if old["kind"] == "ClaimRegistered" and old["inputs"]
              and old["inputs"][1:] == candidates[ref]["inputs"]}
    available = history.lookup(setups) if setups else {}
    revised = list(rows)
    last_gap = {}
    for index, row in enumerate(rows):
        if row["version"] == 1 and row["kind"] in ("AttemptPending", "ExecutionUnavailable"):
            last_gap[row["source"]] = row
        old = prior.get(identity(row["source"], row["key"]))
        if (old and old["version"] == 1 and old["kind"] == row["kind"] and old["inputs"] != row["inputs"]
                and _compatible_inputs(row, old["inputs"], available, last_gap.get(row["source"]))):
            revised[index] = dict(row, inputs=old["inputs"])
    return revised


def _review_gap(row, gap):
    """Earlier imports attached the last missing execution in the review to every unsupported side."""
    data = row["data"]
    return (data["conclusion"] == "open" and not data.get("receipt")
            and gap is not None and gap["source"] == row["source"] and gap["version"] == 1
            and gap["kind"] in ("AttemptPending", "ExecutionUnavailable")
            and gap["key"] == key(data["reviewSha256"], gap["data"]["job"]))


def _compatible_inputs(row, earlier, available, last_gap):
    source, kind, refs, data = row["source"], row["kind"], row["inputs"], row["data"]
    if kind == "ClaimRegistered":
        setup = available.get(earlier[0]) if earlier else None
        return (setup is not None and setup["source"] == source and setup["kind"] == "SetupAvailable"
                and setup["version"] == 1 and earlier[1:] == refs)
    if kind in ("CheckerExecuted", "WorkerOutput"):
        # Originally the worker cited only its claim and collector. Later
        # editions added the execution, then the reused measurement.
        if len(refs) not in (3, 4):
            return False
        job, pin = data["job"], data["executionSha256"]
        if refs[2] != identity(source, key("execution", job, pin)):
            return False
        if len(refs) == 4 and (kind != "WorkerOutput" or refs[3] != identity(source, measurement_key(job, pin))):
            return False
        return earlier == refs[:2] or earlier == refs[:3]
    if kind == "ClaimReviewed" and refs:
        # Check the old order against the attempts imported from these
        # review bytes. The writer checks the gap and its receipt again.
        if len(refs) == 1 and _review_gap(row, last_gap):
            return earlier == [refs[0], identity(source, last_gap["key"])]
        if data["conclusion"] == "withheld at admission":
            # Older readers linked every ungraded row, including another
            # attempt. The new decision names the exact one.
            return (len(refs) == 3 and earlier[:1] == refs[:1] and refs[1] in earlier[1:]
                    and refs[-1] == identity(source, admission_key(data)))
        return (earlier == refs[:-1] and refs[-1] in
                (identity(source, qualification_key(data)), identity(source, population_key(data))))
    return False


def _unbound_selection(row):
    import client_events
    return (row and row["source"] in client_events.CLIENTS and row["kind"] == "ContextSelected"
            and row["version"] == 1 and row["data"].get("invocation") is None
            and client_events.valid_selection(row))


def _action(group, case, invocation, action):
    context = os.environ.get("ITL_EVENT_INPUT") or None
    if context in (invocation, case.registration) or (action == "PlanCheckBlocked" and context == case.blocker):
        context = None
    # A local selection can outlive attribution to its wrapper. A plain
    # application input without that selection still records only the plan.
    if not invocation and (not context or not _unbound_selection(group.history.lookup([context]).get(context))):
        return
    parts = action, invocation, case.registration
    refs = [ref for ref in (case.registration, invocation, context) if ref]
    position = key(*parts, context)
    if action == "PlanCheckBlocked":
        if not case.blocker:
            raise ValueError("plan check stopped without a matching blocker")
        refs.append(case.blocker)
    else:
        if action == "PlanChecked" and case.blocker:
            raise ValueError("plan check omitted the registered blocker")
        # One wrapper can launch several client attempts. Older writers
        # gave every attempt the same slot. Reuse it only for its own inputs.
        if invocation:
            old = identity(case.source, key(*parts))
            prior = group.history.lookup([old]).get(old)
            reuse = prior["inputs"] == refs if prior else context is None
            if reuse:
                position = key(*parts)
    group.add(case.source, position, action, dict(invocation=invocation, planSha256=case.force["planSha256"]), *refs)


def record(root, directory, pin, action):
    """Observe a plan check with questions or a durable revision, before setup is needed."""
    cli = Path(os.environ["ITL_EVENT_CLI"])
    if not cli.is_absolute():
        raise ValueError("ITL_EVENT_CLI must be absolute")
    case = Java(root, directory, plan_only=True)
    if case.force["planSha256"] != pin:
        raise ValueError("plan changed before recording")
    group = JavaGroup(Events(root, cli, timeout=factory_launch.OBSERVER_TIMEOUT))
    case.register(group)
    invocation = os.environ.get("ITL_EVENT_INVOCATION") or None
    if invocation or os.environ.get("ITL_EVENT_INPUT"):
        # Keep the normal append atomic. If the launch or selection belongs
        # to another worktree, the local registration is still authoritative.
        count = len(group.rows)
        local = group.history
        try:
            group.history = factory_launch.guarded(local, invocation)
            _action(group, case, invocation, action)
            added = group.flush()
        except TimeoutError:
            # A lost reply may follow a committed action. Do not try a second write.
            raise
        except (OSError, ValueError) as exc:
            del group.rows[count:]
            group.history = local
            if isinstance(exc, factory_launch.LaunchUnavailable):
                group.rows.append(factory_launch.gap(case.registration))
            added = group.flush()
            print(f"ITL plan action unconfirmed ({type(exc).__name__}). Registration saved. "
                  "Launch in the plan worktree for attribution.", file=sys.stderr)
    else:
        added = group.flush()
    # A narrowed checkout may lack the frozen discovery inputs. Keep the
    # registration and its caller even when the separate link cannot be made.
    if case.pair.get("mergeIntake") and case.plan["claims"]:
        try:
            import workflow_events
            workflow_events.intake(group, case)
            added.extend(group.flush())
        except Exception as exc:
            print(f"ITL merge link gap ({type(exc).__name__}). Recover with import-java CASE --plan-only --workflow.",
                  file=sys.stderr)
    return added


def caller_receipt(output, case, row, raw, *, run=None):
    """Bind the caller execution and scope to the collector. Only review can qualify it."""
    job, side = raw["job"], row["side"]
    task, attempt = row["task"], row["execution"]
    run = run or f"runs/{job}"
    path = f"{run}/receipts/{task}/{attempt}/"
    if row["receipt"] != f"receipts/{task}/{attempt}/result.json":
        raise ValueError("caller receipt differs from its task and execution")
    result = output.output(f"{case}/{path}result.json")
    receipt = json.loads(result)
    conclusion = receipt["conclusion"]
    frozen = json.loads(output.output(f"{case}/{path}plan.json"))["inputs"]
    records = json.loads(output.output(f"{case}/{path}records/execution.json"))["records"]
    verifier, = [r["identities"] for r in records if r["kind"] == "verifier" and r["status"] == "exited"]
    if (frozen["task"] != task or frozen["revisions"] != [side] or verifier["executionId"] != attempt
            or conclusion["attempt"] != attempt or conclusion["claim"] != receipt["claim"]["id"]
            or set(receipt["claim"]["target"]["revisions"]) != {side}):
        raise ValueError("caller receipt belongs to a different execution or side")
    bound = dict(job=job, receipt=path + "result.json", callerSha256=row["callerSha256"],
                 upstreamCommit=raw["revisions"][side], **fields(verifier, "checkedEntry engine bounds"),
                 **fields(frozen["claim"], "assume assert"))
    return bound["receipt"], dict(bound=bound, sha256=digest(result), status=conclusion["status"],
                                  vacuous=conclusion.get("vacuous"),
                                  reproduced=(receipt["evidence"].get("replay") or {}).get("reproduced"))


def selector_receipt(case, output, row, raw, attempt):
    """Requalify the collector's exact selector batch. A worker grade alone is insufficient."""
    import project_evidence
    try:
        from project_formal_predicate import qualify_review
    except ImportError as exc:
        raise ValueError("selector validator unavailable") from exc
    job = raw["job"]
    run = f"runs/{job}/"
    lock = project_evidence.within(case.root, case.handoff["lock"])
    if (output.receipt["sourceCommit"] != attempt["sourceCommit"]
            or digest(lock.read_bytes()) != case.handoff["lockSha256"]):
        raise ValueError("selector source or setup lock differs")
    answer = qualify_review(case.root, case.directory, row, case.plan, case.handoff, raw,
                            output.receipt, case.directory / run)
    q = answer["selectorQualification"]
    for path in (run + "runtime.json", answer["receipt"], q["replayReceipt"], q["controlReceipt"], q["nativeReceipt"]):
        if (not path.startswith(run) or
                project_evidence.within(case.directory, path).read_bytes() != output.output(case.path + "/" + path)):
            raise ValueError("selector evidence differs from the collector")
    return answer


def selector_key(data):
    return key("selector", data["reviewSha256"], data["claim"], data["side"])


def selector_qualification(group, case, name, side, answer, matches):
    if len(matches) != 1 or "selectorQualification" not in answer or "targetQualification" in answer:
        raise ValueError("missing unique selector qualification")
    worker, checked = matches[0]
    # Compare the entire checked answer, including censuses, witness and grade.
    # A JSON boolean must never compare equal to the integer 1 or 0.
    if not checked or key(checked) != key(answer):
        raise ValueError("review disagrees with qualified selector evidence")
    q = checked["selectorQualification"]
    data = dict(claim=name, side=side, planSha256=case.force["planSha256"], reviewSha256=case.review_pin,
                job=Path(checked["receipt"]).parts[1], receipt=checked["receipt"],
                formalConclusion=checked["formalConclusion"], selectorQualificationSha256=key(q),
                **fields(q, "qualifier batchMode selectorCount nativeGrade"))
    return group.add(case.source, selector_key(data), "SelectorQualification", data, worker)


def qualification_key(data):
    return key("caller", data["reviewSha256"], data["claim"], data["side"])


def qualification(group, case, name, side, answer, native, support):
    """A retained Java judgment can cite both a native readback and a later caller job."""
    q = answer["targetQualification"]
    matches = support.get((name, side, q["receipt"]), [])
    if (len(matches) != 1 or len(native) != 1 or not (answer.get("receipt") or "").endswith(f"/native-{side}.json")
            or q.get("previousReceipt", answer["receipt"]) != answer["receipt"]):
        raise ValueError("missing matching caller and native receipts")
    target, checked = matches[0]
    status = q["status"]
    if (not checked or not checked.get("bound") or any(q[k] != v for k, v in checked["bound"].items())
            or status not in ("refuted", "established", "unresolved")
            or answer["formalConclusion"] != ("open" if status == "unresolved" else status)
            or (status != "unresolved" and checked["status"] != status)
            or (status == "established" and checked["vacuous"] is not False)
            or (status == "refuted" and checked["reproduced"] is not True)):
        raise ValueError("reviewed caller scope or conclusion differs from its collected receipt")
    data = dict(claim=name, side=side, planSha256=case.force["planSha256"], reviewSha256=case.review_pin,
                **checked["bound"], receiptSha256=checked["sha256"],
                **fields(q, "status firstOperation previousBounds previousReceipt witnessReplay"))
    return group.add(case.source, qualification_key(data), "CallerQualification", data, *native, target)


def paired_outputs(case, output, raw, measurement):
    """Read the qualified change plan once for all selected questions of a job."""
    from collections import Counter
    import project_review
    from project_evidence import within
    job = raw["job"]
    run = f"runs/{job}/"
    prefix = f"{case.path}/{run}"
    observations, _, observed_pin = measurement
    asset = within(case.root, case.plan["route"]["asset"])
    for name, pin in observations["inputs"].items():
        if digest(within(asset, name).read_bytes()) != pin:
            raise ValueError("paired observations identify a different public caller")
    comparison = within(asset, "comparison.json").read_bytes()
    registration = json.loads(comparison)
    gate = raw.get("roleAdmission") or {}
    if gate.get("blocked"):
        selected = case.directory / run / "selected-comparison.json"
        if selected.read_bytes() != output.output(prefix + selected.name):
            raise ValueError("different collected question subset")
        registration = project_review.admitted_public_questions(registration, gate, selected, observations)
    elif digest(comparison) != observations["comparisonSha256"]:
        raise ValueError("different registered public questions")

    # paired_claims reads applied change-plan files, including binding
    # witnesses. Require the collector's copies before using that reader.
    pins = {}
    for name, item in output.outputs.items():
        if name.startswith(prefix + "change-plan/"):
            if within(case.root, name).read_bytes() != output.output(name):
                raise ValueError("applied change plan differs from the collected bundle")
            pins[name[len(case.path) + 1:]] = item["sha256"]
    path = run + "change-plan/result.json"
    if path not in pins:
        raise ValueError("missing collected change plan")
    answers = project_review.paired_claims(case.root, case.directory / path, case.directory,
                                           case.plan, raw, observations, registration)
    counts = Counter((r["claim"], r["side"]) for r in raw["rows"] if r["kind"] == "finite")
    results = {}
    # A reused change plan can contain extra questions outside the
    # selected assessment. Only the review decides which pairs to cite.
    for claim in case.report["claims"]:
        if claim.get("paired", {}).get("job") != job:
            continue
        name = claim["id"]
        answer = answers[name]
        if (answer["status"] not in ("open", "established", "refuted")
                or answer["receipt"] not in pins or answer["changePlan"] != path
                or any(counts.get((name, side)) != 1 for side in ("parent", "fix"))):
            raise ValueError("paired claim needs its collected receipt and one finite run per side")
        results[name] = (answer, dict(receiptSha256=pins[answer["receipt"]], changePlanSha256=pins[path],
                                      observationsSha256=observed_pin))
    return results


def paired_review(group, case, name, pair, jobs, support):
    """The selected pair can predate either side's latest matching attempt."""
    job = pair["job"]
    selected = (jobs.get(job) or {}).get(name)
    if not selected:
        raise ValueError("paired review lacks a matching fulfilled attempt")
    answer, pins = selected
    # Older reviews give the first operation without its shorter category.
    expected = answer.copy()
    if "stoppedAt" not in pair:
        expected.pop("stoppedAt", None)
    if pair != expected:
        raise ValueError("paired review differs from its qualified change plan")
    inputs = []
    for side in ("parent", "fix"):
        matches = support.get((name, side, f"runs/{job}/observations.json"), [])
        if len(matches) != 1:
            raise ValueError("paired review needs a unique collected attempt for each side")
        inputs.append(matches[0][0])
    pin = case.force["planSha256"]
    data = dict(claim=name, planSha256=pin, reviewSha256=case.review_pin, **pins,
                **fields(answer, "status job receipt changePlan stoppedAt"))
    if "firstOperation" in answer:
        # The full message may include arguments and readback values.
        data["firstOperationSha256"] = digest(answer["firstOperation"].encode())
    return group.add(case.source, key("pair", case.review_pin, name), "PairedClaimReviewed",
                     data, case.claims[pin, name], *inputs)


def describe_pair(pair):
    print(" ", pair["claim"], "enumerated pair", pair["status"], pair["job"], pair["event"])
    if pair["status"] == "open":
        print("    stopped at", pair.get("stoppedAt", "see first operation in the retained review"))


def reviewed(row, by_id):
    """Use only links present at this cut. Never substitute a later edition's outcome."""
    data = row["data"]
    result = dict(**data, event=row["id"], inputs=row["inputs"])
    result.pop("unconfirmedAttempt", None)
    if len(row["inputs"]) == 2 and _review_gap(row, by_id.get(row["inputs"][1])):
        result.update(inputs=row["inputs"][:1], unconfirmedAttempt=row["inputs"][1])
    if data.get("kind") == "complete finite original JVM":
        if census := population_view(row, by_id):
            result["population"] = census
    if data["conclusion"] == "withheld at admission":
        decision = by_id.get(identity(row["source"], admission_key(data)))
        if decision:
            if (decision["kind"] != "AdmissionWithheld" or len(decision["inputs"]) != 1
                    or decision["inputs"][0] not in row["inputs"]
                    or any(decision["data"][k] != data[k] for k in ("claim", "side", "reviewSha256", "planSha256"))):
                raise ValueError("admission belongs to a different review")
            result["admission"] = dict(**decision["data"], event=decision["id"], inputs=decision["inputs"])
    for ref in row["inputs"][1:]:
        retained = by_id.get(ref)
        if retained and retained["kind"] == "AttemptRetained":
            selection = retained["data"]
            if (retained["source"] != row["source"] or
                    any(data[k] != selection[k] for k in ("planSha256", "reviewSha256"))):
                raise ValueError("retained attempt belongs to a different review")
            result["retained"] = dict(**selection, event=ref)
    if data.get("kind") == "qualified-formal" and data["conclusion"] == "open":
        recheck = by_id.get(identity(row["source"], key("recheck", row["id"])))
        if recheck:
            info = recheck["data"]
            if (recheck["kind"] != "SelectorRechecked" or recheck["source"] != row["source"]
                    or len(row["inputs"]) != 2 or recheck["inputs"] != [row["id"], row["inputs"][1]]
                    or any(info[k] != data[k] for k in ("claim", "side", "reviewSha256", "planSha256"))
                    or info["reconstructed"] not in ("established", "refuted", "open")):
                raise ValueError("selector recheck does not identify the published open side")
            result["recheck"] = dict(event=recheck["id"], reconstructed=info["reconstructed"])
    if "selectorQualificationSha256" in data:
        ref = identity(row["source"], selector_key(data))
        selector = by_id[ref]
        info = selector["data"]
        worker, = selector["inputs"]
        source = by_id[worker]
        if (selector["kind"] != "SelectorQualification" or selector["version"] != 1
                or selector["source"] != row["source"] or row["inputs"][1:] != [worker, ref]
                or any(info[k] != data[k] for k in ("claim", "side", "reviewSha256", "planSha256",
                                                   "receipt", "formalConclusion", "selectorQualificationSha256"))
                or source["source"] != row["source"] or source["kind"] != "WorkerOutput"
                or source["data"]["kind"] != "qualified-formal"
                or any(info[k] != source["data"][k] for k in ("claim", "side", "planSha256", "job", "receipt"))):
            raise ValueError("selector qualification belongs to a different worker or review")
        result["selectorQualification"] = dict(**info, event=ref, inputs=[worker])
    caller = by_id.get(identity(row["source"], qualification_key(data)))
    if caller:
        info = caller["data"]
        if (caller["kind"] != "CallerQualification" or caller["source"] != row["source"]
                or any(info[k] != data[k] for k in ("planSha256", "reviewSha256", "claim", "side"))
                or caller["inputs"][0] not in row["inputs"]):
            raise ValueError("caller qualification belongs to a different review")
        result["qualification"] = dict(**info, event=caller["id"], inputs=caller["inputs"])
    return result


def reassessment(row, by_id):
    data = row["data"]
    origin = data["reuse"]
    if set(data["sides"]) != {"parent", "fix"}:
        raise ValueError("reassessment needs the original parent and fix")
    for side, result in data["sides"].items():
        ref = result["event"]
        prior = by_id[ref]
        answer = prior["data"]
        if (ref not in row["inputs"] or prior["kind"] != "ClaimReviewed" or prior["source"] != "java/" + origin["case"]
                or answer["claim"] != data["claim"] or answer["side"] != side or answer["conclusion"] != result["outcome"]
                or any(answer[k] != origin[k] for k in ("planSha256", "reviewSha256"))):
            raise ValueError("reassessment refers to a different side or prior review")
    if fresh := data.get("freshObservation"):
        measurement = by_id[fresh["event"]]
        if (fresh["event"] not in row["inputs"] or measurement["source"] != row["source"]
                or measurement["kind"] != "MeasurementRecorded" or measurement["data"]["job"] != fresh["job"]):
            raise ValueError("reassessment refers to a different measurement")
    if target := data.get("replacement"):
        inspection = by_id[target]
        if (target not in row["inputs"] or inspection["source"] != row["source"]
                or inspection["kind"] != "ColdStartReviewed"
                or any(inspection["data"][k] != data[k] for k in ("reviewSha256", "claim"))
                or {s: t["status"] for s, t in inspection["data"]["targets"].items()} != data["formal"]):
            raise ValueError("reassessment refers to a different cold-start inspection")
    return dict(**data, event=row["id"], inputs=row["inputs"])


def describe_reassessment(item):
    print(" ", item["claim"], "reassessed", item["verdict"], item["subject"], item["event"])
    print("    prior review", item["reuse"]["reviewSha256"][:12], "at", item["reuse"]["commit"])
    for side in ("parent", "fix"):
        result = item["sides"][side]
        print("    reused", side, result["outcome"], result.get("job", "no receipt"), result["event"])
    if measured := item.get("freshObservation"):
        print("    fresh observation", measured["status"], measured["job"], measured["event"])
    if item["formal"]:
        print("    formal", *[s + " " + status for s, status in item["formal"].items()])
    if target := item.get("replacement"):
        print("    later cold-start check", target)
    if "firstOperationSha256" in item:
        print("    open question, follow the original side or see the first operation in the assessment")


def _blocker(plan, by_id):
    """An older registration can gain its blocker when the same bytes are imported again."""
    ref = identity(plan["source"], key("blocker", plan["id"]))
    row = by_id.get(ref)
    if row is None:
        return {}
    if (row["kind"] != "PlanBlockerRecorded" or row["inputs"] != [plan["id"]]
            or row["data"]["planSha256"] != plan["data"]["planSha256"]):
        raise ValueError("plan blocker differs from its registration")
    return dict(blocker=ref, firstBlockerSha256=row["data"]["firstBlockerSha256"])


def plan_action(row, by_id):
    """Resolve one revision position, even if a later amendment restored its bytes."""
    import client_events
    registration, *extra = row["inputs"]
    plan = by_id[registration]
    data, source, kind = row["data"], row["source"], row["kind"]
    invocation = data["invocation"]
    if invocation is not None:
        if not extra or extra.pop(0) != invocation:
            raise ValueError("plan action differs from its invocation")
    elif not extra or not _unbound_selection(by_id.get(extra[0])):
        raise ValueError("plan action needs its local client selection")
    revision, pin = plan["data"]["revision"], data["planSha256"]
    parts = kind, invocation, registration
    blocker = _blocker(plan, by_id)
    if kind == "PlanCheckBlocked":
        if not blocker or extra[-1:] != [blocker["blocker"]]:
            raise ValueError("plan action must name the registered blocker")
        extra.pop()
    context = extra[0] if extra else None
    if (len(extra) > 1 or plan["source"] != source
            or plan["kind"] != "PlanRecorded" or plan["data"]["case"] != source[5:]
            or plan["data"]["planSha256"] != pin or plan["key"] != key("plan", revision, pin)
            or (row["key"] != key(*parts, context) and (not invocation or row["key"] != key(*parts)))):
        raise ValueError("plan action differs from its registration or invocation")
    result = dict(event=row["id"], kind=kind, invocation=invocation, planSha256=pin,
                  registration=registration, revision=revision, **blocker)
    if context:
        result["input"] = context
        selected = by_id.get(context)
        # An arbitrary declared input (even another invocation's context)
        # cannot identify the client attempt that performed this operation.
        if (selected and selected["source"] in client_events.CLIENTS and selected["kind"] == "ContextSelected"
                and client_events.valid_selection(selected) and selected["data"]["invocation"] == invocation):
            result["selection"] = context
    return result


def _plans(by_id, only=None, *, on_gap=None, evidence=None):
    """Group by exact case and bytes. Keep all reviewed editions and unreviewed attempts."""
    import job_evidence
    import writer_events
    if evidence is None:
        evidence = job_evidence.Evidence.for_plans(by_id, on_gap=on_gap, only=only, include_unlinked=only is not None)
    by_id = evidence.rows
    accepted = {}
    for edition in evidence.editions.values():
        for ref in edition["judgments"]:
            accepted.setdefault(ref, []).append(edition["event"])
    groups, registered = {}, {}
    for ref, row in by_id.items():
        source, kind, data = row["source"], row["kind"], row["data"]
        if not source.startswith("java/"):
            continue
        if kind not in ("PlanRecorded", "ClaimRegistered", "ExecutionRecorded", "WorkerOutput",
                        "CheckerExecuted", "ClaimReviewed", "PairedClaimReviewed", "ClaimReassessed",
                        *PLAN_ACTIONS):
            continue
        pin = data.get("planSha256")
        if only is not None and (not isinstance(pin, str) or (source, pin) not in only):
            continue
        if not isinstance(pin, str):
            raise ValueError("missing plan identity")
        plan = groups.setdefault((source, pin), dict(case=source[5:], planSha256=pin, revisions=[],
                                                    claims=[], executions=[], actions=[]))
        if kind == "PlanRecorded":
            plan["revisions"].append(dict(**data, event=ref, at=row["occurred"], **_blocker(row, by_id)))
        elif kind in PLAN_ACTIONS:
            plan["actions"].append(plan_action(row, by_id))
        elif kind == "ExecutionRecorded":
            plan["executions"].append(dict(**data, event=ref))
        elif kind == "ClaimRegistered":
            if data["case"] != plan["case"]:
                raise ValueError("claim belongs to another case")
            item = dict(**data, event=ref, attempts=[], reviews=[], pairs=[])
            registered[ref] = item
            plan["claims"].append(item)
        else:
            claim = registered.get(row["inputs"][0])
            if not claim or any(claim[k] != data[k] for k in ("planSha256", "claim")) or claim["case"] != plan["case"]:
                raise ValueError("missing matching registration")
            if kind in writer_events.JUDGMENTS:
                if kind == "ClaimReviewed":
                    target, answer = "reviews", reviewed(row, by_id)
                elif kind == "ClaimReassessed":
                    target, answer = "reassessments", reassessment(row, by_id)
                else:
                    target, answer = "pairs", dict(**data, event=ref, inputs=row["inputs"])
                if ref in accepted:
                    answer["acceptedReviews"] = accepted[ref]
                claim.setdefault(target, []).append(answer)
            else:
                attempt = dict(**data, event=ref, observation=kind)
                if data["kind"] == "finite":
                    reused = by_id.get(identity(source, measurement_key(data["job"], data["executionSha256"])))
                    if reused:
                        if (reused["kind"] != "MeasurementReused" or
                                any(reused["data"][k] != data[k] for k in ("job", "executionSha256", "planSha256"))):
                            raise ValueError("different reused measurement")
                        attempt["measurement"] = dict(**reused["data"], event=reused["id"])
                claim["attempts"].append(attempt)
    for ident, linked in evidence.plans.items():
        # The collector also indexes standalone registrations. The full
        # claims view checks membership only for round-linked plans, just
        # as when it builds its own index. Selected plans still check both.
        if (only is None and "origin" not in linked) or (only is not None and ident not in only):
            continue
        plan = groups[ident]
        if [fields(c, "event claim") for c in plan["claims"]] != linked["claims"]:
            raise ValueError("claims differ from the recorded registration")
        if "origin" not in linked:
            continue
        plan["origin"] = linked["origin"]
        links = {r["event"]: r["link"] for r in linked["registrations"] if "link" in r}
        for revision in plan["revisions"]:
            if revision["event"] in links:
                revision["link"] = links[revision["event"]]
    return groups


def checked_plans(evidence):
    """Read plans from the same full-stream evidence as the collector and accepted editions."""
    return _plans(evidence.rows, evidence=evidence).values()


def claims(rows, name=None, *, on_gap=None):
    groups = _plans({r["id"]: r for r in rows if r["version"] == 1}, on_gap=on_gap)
    if name is None:
        return list(groups.values())
    selected = []
    for plan in groups.values():
        plan["claims"] = [c for c in plan["claims"] if c["claim"] == name]
        if plan["claims"]:
            observed = {(a["job"], a["executionSha256"]) for c in plan["claims"] for a in c["attempts"]}
            plan["executions"] = [e for e in plan["executions"] if (e["job"], e["executionSha256"]) in observed]
            selected.append(plan)
    return selected


def _summary(plan):
    claims = []
    for claim in plan["claims"]:
        judgments = []
        for group, role, status in (("reviews", "side", "conclusion"), ("pairs", "pair", "status"),
                                    ("reassessments", "reassessment", "verdict")):
            for answer in claim.get(group, ()):
                judgments.append(dict(role=role, status=answer[status],
                    **fields(answer, "event reviewSha256 side formalConclusion formal acceptedReviews")))
        claims.append(dict(claim=claim["claim"], event=claim["event"], judgments=judgments))
    runs = [fields(run, "event job count fulfilled") for run in plan["executions"]]
    return dict(**fields(plan, "case planSha256"), claims=claims, executions=runs)


def connect_turns(rows, turns, *, on_gap=None, evidence=None):
    """Keep plan evidence separate from the work requested by a client."""
    selected = {t["selection"]: t for t in turns if t["selection"]}
    actions = [r for r in rows if r["version"] == 1 and r["kind"] in PLAN_ACTIONS
               and r["source"].startswith("java/") and any(ref in selected for ref in r["inputs"][1:3])]
    if not actions:
        return
    # Compute evidence once per distinct plan, even if many attempts
    # checked it. Keep operations in journal order across plans.
    only = {(r["source"], r["data"]["planSha256"]) for r in actions}
    by_id = evidence.rows if evidence else {r["id"]: r for r in rows if r["version"] == 1}
    details = {}
    for plan in _plans(by_id, only, on_gap=on_gap, evidence=evidence).values():
        summary = _summary(plan)
        links = {r["event"]: r["link"] for r in plan["revisions"] if "link" in r}
        for action in plan["actions"]:
            turn = selected.get(action.get("selection"))
            if turn is None:
                continue
            detail = dict(**fields(action, "event kind registration revision blocker firstBlockerSha256"), **summary)
            if link := links.get(action["registration"]):
                detail.update(origin=plan["origin"], link=link)
            details[action["event"]] = turn, detail
    for row in actions:
        if row["id"] in details:
            turn, detail = details[row["id"]]
            turn.setdefault("planActions", []).append(detail)


def describe_side(side):
    formal = f' · formal {side["formalConclusion"]}' if "formalConclusion" in side else ""
    print(" ", side["claim"], side["side"], side["conclusion"] + formal, side["event"])
    if census := side.get("population"):
        print("    selectors", len(census["selectors"]), "under", json.dumps(census["guard"]),
              "control", census["control"], "predicted", census["predicted"], "observed", census["observed"],
              census["event"])
    if admission := side.get("admission"):
        print("    admission", admission["job"], admission["event"])
    if attempt := side.get("unconfirmedAttempt"):
        print("    unconfirmed attempt link", attempt)
    if retained := side.get("retained"):
        origin = retained["origin"]
        print("    retained", retained["job"], "from", origin["case"], "revision", origin["revision"], retained["event"])
    if check := side.get("recheck"):
        print("    published open · separate selector recheck", check["reconstructed"], check["event"])
    if q := side.get("qualification"):
        print("    caller", q["status"], q["job"], q["event"])
        blocker = q.get("firstOperation")
    elif q := side.get("selectorQualification"):
        print("    selectors", q["selectorCount"], q["formalConclusion"], q["job"], q["event"])
        blocker = side.get("checkerBlocker")
    elif side.get("formalConclusion") in ("refuted", "established"):
        print("    no linked caller receipt in this snapshot")
        blocker = None
    else:
        blocker = side.get("checkerBlocker") or side.get("blocker")
    if blocker:
        print("   ", json.dumps(blocker))


def describe(reports):
    for report in reports:
        print(report["case"], report["planSha256"][:12])
        if origin := report.get("origin"):
            print("  merge", origin["merge"], "discovery", origin["discovery"], "selection", origin["selection"])
            print("  admission", origin["parent"], "round", origin["round"], origin["slot"], origin["membership"])
        for revision in report["revisions"]:
            label = ["after evidence"] if revision.get("afterEvidence") else []
            print("  revision", revision["revision"], *revision.get("kinds", []), *label, revision["event"])
            if "blocker" in revision:
                print("    registered blocker", revision["blocker"])
            if "link" in revision:
                print("    merge link", revision["link"])
        for action in report["actions"]:
            print(" ", action["kind"], "revision", action["revision"], "invocation", action["invocation"] or "unconfirmed", action["event"])
            if "selection" in action:
                print("    client selection", action["selection"])
        for run in report["executions"]:
            print("  job", run["job"], run["count"], "rows",
                  "fulfilled" if run["fulfilled"] else "unfulfilled", run["event"])
        for claim in report["claims"]:
            print(" ", claim["claim"], json.dumps(claim["statement"]), claim["event"])
            for attempt in claim["attempts"]:
                print("   ", attempt["side"], attempt["kind"], attempt["job"], attempt["event"])
                if measurement := attempt.get("measurement"):
                    print("      measured by", measurement["measuredBy"], measurement["event"])
            for name, render in (("reviews", describe_side), ("pairs", describe_pair),
                                 ("reassessments", describe_reassessment)):
                for answer in claim.get(name, []):
                    render(answer)
                    for event in answer.get("acceptedReviews", []):
                        print("    accepted review", event)
            if not claim["reviews"] and not claim["pairs"] and not claim.get("reassessments"):
                print("    no recorded review")
