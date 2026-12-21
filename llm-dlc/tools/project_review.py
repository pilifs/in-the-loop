"""Build the maintainer's PR review from the frozen plan and the collector's verified job outputs."""
from __future__ import annotations

from collections import Counter
from datetime import datetime
from project_qualifiers import QUALIFIERS
from review_conditions import relative, setup_conditions
import json
from pathlib import Path
import sys

from project_evidence import JobOutput, ROOT, describe_members, digest, job_setup, load, ordered_inputs, original_jars, pinned_runtime, registered_plan, route_task, scoped_runtime, target_side, verify_public_runtime, within, write
from project_pr import Problem, atomic_text, folder, public_reason

sys.path.insert(0, str(ROOT / "examples/tools"))
from targets import public_comparison, workflow
import build
import result_format
import project_routing
import review_findings
import project_assessment


def verify_target(directory, row, plan, handoff, job):
    base = directory / "runs" / job
    receipt = base / row["receipt"]
    if not receipt.resolve().is_relative_to(base.resolve()):
        raise Problem("target receipt outside this run")
    ident, side = row["execution"], row["side"]
    source = next(c for c in plan["claims"] if c["id"] == row["claim"])
    task = source["tasks"][side]
    asset = within(ROOT, plan["route"]["asset"])
    target = load(asset / "target.json")
    alias = target_side(target, side, handoff["revisions"][side])
    if receipt != base / "receipts" / task / ident / "result.json":
        raise Problem("receipt path does not bind the requested execution and task")
    data = load(receipt)
    frozen = load(receipt.parent / "plan.json")
    execution = receipt.parent.parent / "executions" / ident
    attempt = load(execution / "attempt.json")
    if (attempt.get("job") != job or attempt.get("id") != ident or attempt.get("task") != task
            or frozen["key"] != workflow.canonical_digest(frozen["inputs"])
            or frozen["inputs"]["task"] != task or frozen["inputs"]["revisions"] != [alias]):
        raise Problem("the qualified receipt was not produced for this job, revision and task")
    claim = frozen["inputs"]["claim"]
    actual_claim = within(within(ROOT, plan["route"]["asset"]), claim["file"])
    if digest(actual_claim.read_bytes()) != claim["sha256"]:
        raise Problem("the target receipt evaluated another claim")
    if (data["format"] != 2 or data["claim"]["target"]["revisions"] != {alias: handoff["revisions"][side]}
            or data["conclusion"]["attempt"] != ident or data["conclusion"]["claim"] != data["claim"]["id"]):
        raise Problem("the target conclusion belongs to another revision or claim")
    try:
        build.check_result(receipt.parent, result_format.view(data))
    except SystemExit as exc:
        raise Problem(f"the qualified target bundle failed validation: {exc}") from None
    records = load(receipt.parent / "records/execution.json")["records"]
    verifier = next(r for r in records if r["kind"] == "verifier")["identities"]
    control = next(r for r in records if r["kind"] == "jvm-control" and r["status"] == "exited" and r["exitCode"] == 0)
    prepared_task = route_task(plan, handoff)
    prepared = {a["sha256"] for a in original_jars(handoff, prepared_task)[side]}
    cp = verifier["classpath"][alias]
    originals = [a["sha256"] for a in cp if a["role"] == "original"]
    if (not originals or not set(originals) <= prepared or verifier["commits"] != {alias: handoff["revisions"][side]}
            or control["identities"]["commit"] != handoff["revisions"][side] or verifier["executionId"] != ident
            or control["identities"]["executionId"] != ident or verifier["gaps"] != "strict"):
        raise Problem("the strict checker and the public JVM control must bind the original setup bytes")
    lock = load(ROOT / handoff["lock"])
    jdk = next(t for t in lock["entries"] if t["id"] == handoff["jdk"]["id"])
    if any(ids.get("jdkRelease", {}).get(k) != value for ids in (control["identities"], verifier)
           for k, value in jdk["release"].items()):
        raise Problem("the checker or JVM control ran on a different JDK release than setup")
    status = data["conclusion"]["status"]
    result = {"claim": row["claim"], "side": side, "kind": "open", "conclusion": status,
              "receipt": relative(receipt, directory), "bytecode": originals, "checkedEntry": verifier["checkedEntry"],
              "bounds": verifier["bounds"], "assume": claim.get("assume"), "assert": claim.get("assert"),
              "jdk": verifier.get("jdk"), "engine": verifier["engine"]}
    if plan.get("routingSha256"):
        result["jdk"] = jdk["release"].get("JAVA_RUNTIME_VERSION")
    if adapter := claim.get("adapter"):
        correspondence = load(execution / "correspondence.json")
        if not any(c["revision"] == alias and c["entry"] == adapter["entry"] and c["cases"] == adapter["cases"]
                   and not c["disagreements"] for c in correspondence):
            raise Problem("the declared adapter has no successful correspondence control on this deployment")
        result.update(correspondence=relative(execution / "correspondence.json", directory), mapping=adapter["mapping"])
    if status == "established" and data["conclusion"]["vacuous"] is False:
        result["kind"] = "formal proof"
    elif status == "refuted" and (data["evidence"].get("replay") or {}).get("reproduced") is True:
        result.update(kind="qualified counterexample", witness=data["evidence"].get("counterexamples"))
    elif status in ("established", "refuted"):
        # Both the plain review and a later assessment read the side's
        # conclusion. The latter drops kind, so setting kind=open alone can
        # turn a vacuous proof or unreplayed witness into a reported fix.
        reason = ("the checker did not establish non-vacuity" if status == "established" else
                  "replay did not confirm the checker counterexample")
        result.update(checkerConclusion=status, conclusion="open", blocker=data["evidence"].get("problem") or reason)
    else:
        result["blocker"] = data["evidence"].get("problem") or "the checker has no independently qualified conclusion"
    return result


def finite(directory, row, plan, raw, observations, runtime=None):
    side, ident = row["side"], row["claim"]
    claim = next(c for c in plan["claims"] if c["id"] == ident)
    measured = [(name, r) for name, deployment in observations["deployments"].items() for r in deployment["observations"]
                if r["id"] == ident and r["side"] == side]
    if len(measured) != 1 or measured[0][1]["outcome"] != row["outcome"] or not raw.get("classpath"):
        raise Problem("finite observation disagrees with the original JVM output or lacks its classpath")
    name, trial = measured[0]
    if (pins := claim.get("preparedClasses")) is not None or "classBindings" in trial or trial.get("bindingBlocker"):
        bindings = trial.get("classBindings",{})
        expected_classes = (pins or {}).get(side,{})
        caller = observations["deployments"][name]
        compiled = caller.get("callerClassesBySide",{}).get(side,caller.get("callerClasses",{}))
        reason = trial.get("bindingBlocker")
        if not reason and (not expected_classes.get("PublicCaller") or expected_classes["PublicCaller"] != compiled.get("PublicCaller.class")
                or {cls:info.get("sha256") for cls,info in bindings.items()} != expected_classes):
            reason = "the executed caller or claim-relevant class differs from its prepared bytes"
        if not reason:
            runtime = runtime or load(directory/"runs"/raw["job"]/"runtime.json")
            deployment = runtime["deployments"][name]
            for cls,index in public_comparison.call_providers(claim,deployment).items():
                entry = deployment["classpath"][side][index]
                info = bindings.get(cls,{})
                if info.get("provider") != Path(entry).name or info.get("classpathEntry") != entry:
                    reason = f"{cls}: the loaded provider differs from the registered classpath entry {entry}"
        if reason:
            return {"claim":ident, "side":side,"kind":"open","conclusion":"open","blocker":reason,
                    "observation":trial["outcome"],"receipt":f"runs/{raw['job']}/observations.json"}
    if "deployment" in claim and (claim["deployment"] != name or name not in raw["classpath"]):
        raise Problem("the finite observation ran on a different registered deployment")
    expected = claim.get("expected", {}).get(side)
    agrees = expected is None or public_comparison.agrees(expected, row["outcome"])
    return {"claim": ident, "side": side, "kind": "finite original JVM",
            "conclusion": "observed only" if expected is None else "matched" if agrees else "unexpected difference",
            "observation": row["outcome"], "receipt": f"runs/{raw['job']}/observations.json",
            **({"deployment": name} if "deployment" in claim else {}),
            **({"exceptionContext": trial["exceptionContext"]} if trial.get("exceptionContext") else {})}


def graded_under(directory, raw, out, kept, receipt):
    """An attempt made under an earlier plan, graded against that plan: each finite observation it recorded, held to
    the prediction the plan it ran under made for it. None when the plan it names is not one this comparison keeps
    (`plan-revisions/`, project_plan.kept_plans), or the attempt did not pass, or it recorded no finite observation.

    A revision can change a prediction after an attempt has contradicted it, and the next attempt then matches. The
    revision is labelled, and this is the other half: the contradicted grade stays on the page. It is a grade of the
    attempt's own collected outcomes against that plan's predictions, and no more: the artifacts' binding to the
    setup is checked for the attempts made under the plan in force, not again here (`basis`)."""
    earlier = kept.get(raw.get("planSha256"))
    if (not earlier or receipt["status"] != "passed" or (receipt.get("fulfillment") or {}).get("state") != "fulfilled"
            or not raw.get("observations") or not (out / "observations.json").is_file() or not (out / "runtime.json").is_file()):
        return None
    observations = load(out / "observations.json")
    if observations.get("runtimeSha256") != digest((out / "runtime.json").read_bytes()):
        return None
    rows = []
    for row in raw["rows"]:
        if row.get("kind") != "finite":
            continue
        try:
            answer = finite(directory, row, earlier["plan"], raw, observations)
            rows.append({k: answer[k] for k in ("claim", "side", "conclusion", "observation")})
        except (Problem, StopIteration, KeyError) as exc:
            rows.append({"claim": row["claim"], "side": row["side"], "conclusion": "not graded",
                         "why": str(exc) or "the plan it ran under registers no such claim"})
    if not rows:
        return None
    return {"revision": earlier["revision"], "planSha256": raw["planSha256"], "rows": rows,
            "basis": "the attempt's own collected outcomes, held to the predictions of the plan it ran under; its artifacts' "
                     "binding to the setup is not checked again here"}


def graded_lines(attempt):
    """What the review says of an attempt graded against the plan it ran under (graded_under): which plan, each
    observation that plan's prediction did not expect, how many agreed, and what the grade rests on."""
    graded = attempt.get("gradedAgainst")
    if not graded:
        return []
    which = "the plan as frozen" if not graded["revision"] else f"revision {graded['revision']} of the plan"
    apart = [r for r in graded["rows"] if r["conclusion"] not in ("matched", "observed only")]
    said = ("; ".join(f"`{r['claim']}` at the {r['side']}: {r['conclusion']}"
                      + (f" (observed {json.dumps(r['observation'], ensure_ascii=False)})" if "observation" in r else "") for r in apart)
            + f"; the other {len(graded['rows']) - len(apart)} of its {len(graded['rows'])} finite observation(s) do not contradict that plan"
            if apart else f"none of its {len(graded['rows'])} finite observation(s) contradicts that plan's predictions")
    return ["", f"Attempt `{attempt['job']}` ran under {which}, and is graded against it: {said}. This grades {graded['basis']}."]


def current_public_caller(root, asset, observations, revision, selected=None):
    registered = {**observations["inputs"], "comparison.json": observations["comparisonSha256"]}
    if selected is not None:
        if digest(selected.read_bytes()) != observations["comparisonSha256"]:
            raise Problem("the selected caller histories differ from their registered bytes")
        registered.pop("comparison.json")
    current = True
    for name, sha in registered.items():
        path = within(asset, name)
        if path.is_file() and digest(path.read_bytes()) == sha:
            continue
        source = job_setup.shown(revision, str(path.relative_to(root)))
        if source is None or digest(source) != sha:
            raise Problem("finite JVM evidence does not match the caller in its job source")
        current = False
    return current


def admitted_public_questions(original, gate, selected, observations):
    raw = selected.read_bytes()
    questions = [q for q in original["questions"] if q["id"] in gate["eligible"]]
    if digest(raw) != observations["comparisonSha256"] or json.loads(raw) != {**original, "questions": questions}:
        raise Problem("the subset measured is not the exact admitted set of original questions")
    ids = {q["id"] for q in questions}
    if any(row["id"] not in ids for d in observations["deployments"].values() for row in d["observations"]):
        raise Problem("the JVM measured a history outside the admitted public comparison")
    return {**original, "questions": questions}


def paired_claims(root, path, directory, plan, raw, observations, registration=None):
    """Check a collected application change plan against this caller's independent original-JVM evidence."""
    from targets import change_plan
    measured = load(path)
    if (measured.get("schema") != change_plan.SCHEMA or measured.get("change") != plan["url"]
            or measured.get("executionState") != "complete"):
        raise Problem("the change plan does not cover the registered project comparison")
    change_plan.saved_bindings(measured, path.parent)
    if registration is None:
        registration = load(within(root, plan["route"]["asset"]) / "comparison.json")
    if registration.get("source", plan["url"]) != plan["url"] or registration["revisions"] != plan["revisions"]:
        raise Problem("public registration identifies another comparison")
    questions = {row["id"]: row for row in registration["questions"]}
    actual = {(r["id"], r["side"]): r["outcome"] for r in observations["deployments"]["pins"]["observations"]}
    for side, key in (("parent", "old"), ("fix", "new")):
        launch = measured["launches"][key]["production"]
        roots = {r["deploymentPath"]: r["sha256"] for r in launch["classpath"]}
        bound = [roots[name] for name in launch["orderedRoots"]]
        if (launch["commit"] != plan["revisions"][side] or launch["clientIndex"] != 0
                or bound[1:] != [a["sha256"] for a in raw["classpath"]["pins"][side]]):
            raise Problem("change plan used a different original classpath or revision")
    if set(questions) != {r["id"] for r in measured["claims"]} or len(questions) != len(measured["claims"]):
        raise Problem("the change plan's claims differ from the frozen public questions")
    results = {}
    for node in measured["claims"]:
        ident = node["id"]
        question = questions[ident]
        old, new = (question["expected"][s] for s in ("parent", "fix"))
        expected_intent = "preserve" if old == new else {"allowedChanges": [{"input": 0, "expectedNew": new}]}
        if (node["domain"] != [{"args": question["args"], "expected": old}] or node["intent"] != expected_intent
                or node["statement"] != question["history"] or node["scope"] != question["basis"]):
            raise Problem("change-plan domain or prediction differs from the registered question")
        status = node["status"]
        if status in ("established", "refuted"):
            children = node.get("children", [])
            if (len(children) != 1 or not node.get("receipt")
                    or any(children[0].get(key) != actual[ident, side]
                           for side, key in (("parent", "old"), ("fix", "new")))):
                raise Problem("qualified change-plan readbacks disagree with the independent public caller")
        receipt = node.get("receipt")
        evidence = within(path.parent, receipt["path"]) if receipt else path
        results[ident] = {"status": status, "job": raw["job"], "receipt": relative(evidence, directory),
                          "changePlan": relative(path, directory)}
        if status == "open":
            detail = node.get("reason")
            for child in node.get("children", []):
                if not detail and child.get("old") is not None and child["old"] != old:
                    detail = (f"Compare the parent readback for {child['arguments']} with the registered prediction. "
                              f"Expected {old}, observed {child['old']}")
                    if child["old"] == actual.get((ident, "parent")):
                        results[ident]["stoppedAt"] = "parent prediction"
            results[ident]["firstOperation"] = str(detail or "qualify both original JVM readbacks")
    return results


def linkage_stops(out, registration, observations):
    """A shared unexpected linkage failure on the independent control leaves that deployment unmeasured."""
    err = {"java.lang.NoClassDefFoundError","java.lang.UnsupportedClassVersionError","java.lang.NoSuchMethodError",
           "java.lang.IncompatibleClassChangeError","java.lang.UnsatisfiedLinkError"}
    claims = {c["id"]:c for c in registration.get("claims",[])}
    stops = {}
    for side in ("parent","fix"):
        rows = [r for deploy in observations.get("deployments",{}).values() for r in deploy["observations"] if r["side"]==side]
        if not rows or not any(claims.get(r["id"],{}).get("role","").lower()=="control" for r in rows):
            continue
        failures = set()
        for row in rows:
            thrown = row["outcome"].get("throws")
            if not thrown or claims.get(row["id"], {}).get("expected", {}).get(side, {}).get("throws") == thrown:
                break
            context = row.get("exceptionContext") or {}
            chain = context.get("types") or [thrown]
            if chain[0] != thrown or not (linkage := next((exc for exc in chain if exc in err), None)):
                break
            failures.add((linkage, context.get("missingClass")))
        else:
            if len(failures) == 1:
                failure, missing = failures.pop()
                stops[side] = {"operation": "link the original public caller and its unchanged control",
                               "exception": failure, "evidence": f"runs/{out.name}/observations.json",
                               **({"missingClass": missing} if missing else {})}
    return stops


def earlier_stops(root, directory, path, raw, revision):
    """Recover a superseded attempt's diagnostics from its own registration and physical observations."""
    if not path.is_file() or not raw.get("observations"):
        return {}
    plan_bytes = job_setup.shown(revision, (directory.relative_to(root) / "plan.json").as_posix())
    if plan_bytes is None or digest(plan_bytes) != raw["planSha256"]:
        raise Problem("the earlier change plan does not match its job source")
    plan = json.loads(plan_bytes)
    if plan["url"] != raw["url"] or plan["revisions"] != raw["revisions"]:
        raise Problem("the earlier plan identifies another project comparison")
    asset = within(root, plan["route"]["asset"])
    comparison = job_setup.shown(revision, (asset.relative_to(root) / "comparison.json").as_posix())
    observations = load(within(path.parent.parent, raw["observations"]))
    if digest((path.parent.parent / "runtime.json").read_bytes()) != observations["runtimeSha256"]:
        raise Problem("the earlier JVM observations identify another runtime")
    if comparison is None:
        raise Problem("the earlier public registration does not match its job source")
    gate = raw.get("roleAdmission") or {}
    if gate.get("blocked"):
        registration = admitted_public_questions(json.loads(comparison), gate, path.parent.parent / "selected-comparison.json", observations)
    elif digest(comparison) == observations["comparisonSha256"]:
        registration = json.loads(comparison)
    else:
        raise Problem("the earlier public registration does not match its job source")
    conclusions = paired_claims(root, path, directory, plan, raw, observations, registration)
    return {key: result for key, result in conclusions.items() if result["status"] == "open"}


def verify_supporting_providers(root, task, receipt, primary, deploy, questions, support):
    """Accept a loaded dependency only alongside the project class the caller tests."""
    from project_evidence import task_receipt

    if primary not in deploy["providers"] or primary in support or not questions:
        raise Problem("a dependency cannot replace the original public provider")
    for question in questions:
        used = public_comparison.call_providers(question, deploy)
        if support.keys() & used.keys() and primary not in used:
            raise Problem(f"{question['id']}: a dependency needs the original public provider on the same call")

    ready = task_receipt(root, task)
    bundle = ready["bundle"]
    bundle_digest = job_setup.readiness.tree_digest(bundle["files"])
    matched = next((entry for entry in receipt.get("readiness", [])
                    if entry["key"] == task["receiptKey"] and entry.get("bundleDigest") == bundle_digest), None)
    if bundle_digest != bundle["digest"] or matched is None:
        raise Problem("the provider bundle differs from the collected job's prepared inputs")
    files = {(row["path"], row["sha256"]) for row in bundle["files"]}
    held_cache = None

    def held_matches(row):
        nonlocal held_cache
        if held_cache is None:
            operation = ready.get("operation") or {}
            if not operation and task.get("operation"):
                op_path = within(root, task["operation"])
                operation = load(op_path) if op_path.is_file() else {}
            ready_reads = {r["path"]: r["sha256"] for r in ready.get("reads") or []
                           if isinstance(r, dict) and r.get("verified") is True and r.get("path") and r.get("sha256")}
            job_reads = {r["path"]: r["sha256"] for r in matched.get("reads") or []
                         if isinstance(r, dict) and r.get("verified") is True and r.get("path") and r.get("sha256")}
            held_cache = []
            for item in (operation.get("door") or {}).get("held") or []:
                read_path = item.get("read") if isinstance(item, dict) else None
                if not read_path:
                    continue
                expected = ready_reads.get(read_path)
                if not expected or job_reads.get(read_path) != expected:
                    continue
                try:
                    tree = job_setup.storage.host_path(read_path)
                    actual = job_setup.readiness.read_digest(tree)[0] if tree.is_dir() else None
                except (OSError, job_setup.storage.Held):
                    actual = None
                if actual == expected:
                    held_cache.append(tree)
        name = Path(row["file"]).name
        expected_sha = row["sha256"]
        for tree in held_cache:
            candidates = []
            if row.get("coordinates") and len(row["coordinates"].split(":")) == 3:
                group, artifact, version = row["coordinates"].split(":")
                candidates.append(tree / group.replace(".", "/") / artifact / version / name)
            candidates.extend(sorted(tree.rglob(name)))
            for candidate in candidates:
                if candidate.is_file() and digest(candidate.read_bytes()) == expected_sha:
                    return True
        return False

    for cls, row in support.items():
        if row.get("bundle") is not None:
            if (row["bundle"], row["sha256"]) not in files:
                raise Problem(f"{cls}: the supporting provider is absent from the prepared bundle")
        elif not held_matches(row):
            raise Problem(f"{cls}: the supporting provider is absent from the prepared bundle")


def select_side(previous, answer, attempt):
    """Select between attempts already bound to this registration and handoff."""
    raw = answer.get("checkerConclusion")
    qualified = previous and previous["kind"] != "open"
    if answer["kind"] == "open" and (raw or qualified):
        attempt.setdefault("openTargets", []).append({
            k: answer[k] for k in ("claim", "side", "receipt", "checkerConclusion", "blocker") if k in answer
        })
        # The retry recorded the same verdict without qualifying it, or reached none (a timeout, a failed operation).
        # Neither contradicts the answer an earlier attempt qualified. Keep that answer and its receipt, and leave
        # this attempt in the history.
        if qualified and raw in (None, previous["conclusion"]):
            return previous
    if qualified and previous["conclusion"] != answer["conclusion"]:
        key = answer["claim"], answer["side"]
        raise Problem(f"successful attempts disagree on {key}")
    return answer


def collect(root, pair, view):
    from review_preparation import private_case
    private_case(root, folder(pair))
    directory = root / folder(pair)
    plan = registered_plan(directory, pair)
    handoff = load(directory / "handoff.json") if (directory / "handoff.json").is_file() else None
    routing = project_routing.checked(directory, pair)
    if plan.get("reuse"):
        if not routing or not pair.get("assessment"):
            raise Problem("prior evidence requires a separately registered reassessment")
        reviewed = project_assessment.collect(root, pair, plan, routing, view, collect_original=collect)
        from project_observations import attach, attach_inspection
        attach(root, pair, reviewed, view)
        attach_inspection(root, pair, reviewed, view)
        from project_protocol import attach as attach_protocol
        attach_protocol(root, pair, reviewed, view)
        return reviewed
    if routing and routing["decision"] == "scope":
        if handoff != project_routing.source_handoff(directory, pair):
            raise Problem("the source handoff must match this assessment and its pinned trees")
        return project_routing.source_report(pair, plan, routing, handoff)
    current = {j["id"]: j for j in view["jobs"]}
    source_case, owner = folder(pair), pair["entry"]
    plan_sha = digest((directory / "plan.json").read_bytes())
    retained = plan.get("retainedAttempt")
    if retained:
        from project_evidence import retained_registration
        source_case, owner = retained_registration(root, pair, plan)
        plan_sha = retained["planSha256"]
        history = [{"job": retained["job"]}]
    else:
        selection = plan.get("verificationBatch", {"name": pair["entry"] + "-proof", "row": "review"})
        batch = within(root / "verification/batches", selection["name"] + ".json")
        history = load(batch)["rows"].get(selection["row"], {}).get("history", []) if batch.exists() else []
    attempts, conclusions = [], {}
    pending = False
    first_useful = None
    inventory = None
    fresh_builds = []
    member_summaries = {}
    paired = {}
    kept_plans = None  # the plans this comparison has had on record, read when an attempt names an earlier one
    for item in history:
        job = item["job"]
        state = current.get(job, {})
        reason = "awaiting a collected job receipt"
        attempt = {"job": job, "state": state.get("state", "unknown")}
        attempts.append(attempt)
        if not state.get("result") or state["result"].get("where") in ("staged", "staged-elsewhere"):
            attempt["blocker"] = public_reason(state.get("why") or "") or reason
            if job == history[-1]["job"] and attempt["state"] not in ("blocked", "invalid"):
                pending = True
            continue
        evidence = JobOutput(root, job, state["result"])
        receipt = evidence.receipt
        if ("verificationBatch" in plan or pair.get("assessment") or routing) and receipt["job"]["spec"].get("case") != owner:
            raise Problem("the selected batch row belongs to another project comparison")
        if retained and digest(evidence.raw) != retained["receiptSha256"]:
            raise Problem("the collector returned a different receipt for the retained attempt")
        attempt.update(status=receipt["status"], execution=receipt.get("execution"), fulfillment=receipt.get("fulfillment"),
                       sourceCommit=receipt["sourceCommit"], finishedAt=receipt["finishedAt"], receiptSha256=digest(evidence.raw),
                       specification=relative(root / receipt["job"]["path"], directory))
        if routing:
            attempt["wallSeconds"] = (receipt.get("usage") or {}).get("wallSeconds")
        prefix = (source_case / "runs" / job).as_posix() + "/"
        out = directory / "runs" / job
        if retained and (prefix + "execution.json" not in evidence.outputs
                         or any(not name.startswith(prefix) for name in evidence.outputs)):
            raise Problem("the retained attempt needs its original execution and case-owned output inventory")
        for name in evidence.outputs:
            if name.startswith(prefix):
                content = evidence.output(name)
                dest = within(directory, str(Path("runs") / job / name.removeprefix(prefix)))
                if dest.exists() and dest.read_bytes() != content:
                    raise Problem(f"previously retained evidence differs at {name}")
                dest.parent.mkdir(parents=True, exist_ok=True)
                if not dest.exists():
                    dest.write_bytes(content)
        path = out / "execution.json"
        if not path.exists():
            attempt["blocker"] = next(iter(receipt.get("attention", [])), "the job produced no execution record")
            continue
        raw = load(path)
        if raw.get("blocker"):
            attempt["blocker"] = raw["blocker"]
        first_stop = out / "first-stop.json"
        if first_stop.is_file():
            attempt["firstStopReceipt"] = relative(first_stop, directory)
        change_path = out / "change-plan/result.json"
        withheld = "finiteWithheld" in raw
        # Check the collector's inventory before opening any optional file.
        # A prior readback can have left files in this directory.
        if withheld and (prefix + "execution.json" not in evidence.outputs
                         or prefix + "runtime.json" not in evidence.outputs
                         or "observations" in raw or "measurement" in raw
                         or prefix + "observations.json" in evidence.outputs
                         or change_path.is_file() or prefix + "change-plan/result.json" in evidence.outputs):
            raise Problem("withheld finite questions require a collected execution and runtime without caller outputs")
        if change_path.is_file():
            attempt["changePlan"] = relative(change_path, directory)
        if raw.get("job") != job or raw["url"] != pair["url"] or raw["revisions"] != plan["revisions"]:
            raise Problem("the collected job output belongs to a different project comparison")
        ops = {}
        if routing and raw.get("observations") and (out/"observations.json").is_file():
            registered = job_setup.shown(receipt["sourceCommit"],str(source_case/"plan.json"))
            if registered and digest(registered) == raw["planSha256"]:
                ops = linkage_stops(out,json.loads(registered),load(out/"observations.json"))
                if ops:
                    attempt["operationalStops"] = ops
                    attempt["blocker"] = next(iter(ops.values()))["exception"]+" during the original caller and its control"
        if (raw["planSha256"] != plan_sha or not handoff
                or raw["handoffSha256"] != digest((directory / "handoff.json").read_bytes())):
            if retained:
                raise Problem("the retained execution does not bind the original plan and current setup handoff")
            if not attempt.get("blocker"):
                attempt["previousRegistration"] = "recorded against the preceding version of the plan or setup"
            attempt["evidence"] = relative(path, directory)
            # Made under a plan a later phase revised: its finite observations are graded against the plan it ran
            # under, so that a prediction revised after this attempt contradicted it keeps that grade on the page.
            if kept_plans is None:
                import project_plan
                kept_plans = project_plan.kept_plans(directory)
            if graded := graded_under(directory, raw, out, kept_plans, receipt):
                attempt["gradedAgainst"] = graded
            if (receipt["status"] == "passed" and (receipt.get("fulfillment") or {}).get("state") == "fulfilled"
                    and any(r["kind"] in ("finite", "target") for r in raw["rows"])):
                attempt["openPairedClaims"] = earlier_stops(root, directory, change_path, raw, receipt["sourceCommit"])
                earlier = job_setup.shown(receipt["sourceCommit"], str(folder(pair) / "plan.json"))
                if earlier and digest(earlier) == raw["planSha256"] and first_useful is None:
                    first_useful = receipt["finishedAt"]
            continue
        attempt["evidence"] = relative(path, directory)
        if retained:
            attempt["retainedFrom"] = {"assessment": retained["assessment"], "revision": retained["revision"],
                                       "planSha256": plan_sha}
        if receipt["status"] != "passed" or (receipt.get("fulfillment") or {}).get("state") != "fulfilled":
            attempt.setdefault("blocker", next(iter(receipt.get("attention", [])), "the job did not fulfill its outputs"))
            continue
        blocked = {}
        selected = None
        gate = {}
        if routing:
            from project_environment import execution_admission
            gate = execution_admission(root, pair, plan, handoff, raw)
            blocked = gate["blocked"]
        import project_schedule_cover
        worker_schedule = not retained and project_schedule_cover.is_worker_execution(plan)
        observations = load(out / "observations.json") if raw.get("observations") else {}
        if observations or withheld:
            asset = within(root, plan["route"]["asset"])
            runtime = load(out / "runtime.json")
            registration = None
        if withheld:
            if not worker_schedule or not blocked:
                raise Problem("only an independent schedule may omit all withheld finite questions")
            comparison = (asset / "comparison.json").read_bytes()
            runtime_path = prefix + "runtime.json"
            if (comparison != job_setup.shown(receipt["sourceCommit"], str(asset.relative_to(root) / "comparison.json"))
                    or raw.get("finiteWithheld") != {"comparisonSha256": digest(comparison),
                                                      "runtimeSha256": digest(evidence.output(runtime_path))}):
                raise Problem("the withheld finite questions must bind the registered comparison and runtime without observations")
        if observations:
            if observations["runtimeSha256"] != digest((out / "runtime.json").read_bytes()):
                raise Problem("finite JVM observations do not bind the executed runtime")
            # An attempt that took an earlier attempt's observations (project_reuse.py) says which, and they must
            # be that attempt's own collected records, byte for byte.
            import project_reuse
            try:
                reused = project_reuse.checked_reuse(root, directory, job, raw, {j: s.get("result") for j, s in current.items()})
            except ValueError as exc:
                raise Problem(str(exc)) from None
            if reused:
                attempt["reusedObservations"] = reused
            if blocked:
                selected = out / "selected-comparison.json"
                original = load(asset / "comparison.json")
                registration = admitted_public_questions(original, gate, selected, observations)
            if not current_public_caller(root, asset, observations, receipt["sourceCommit"], selected):
                attempt["previousRegistration"] = "earlier caller or finite comparison, verified at the original job revision"
                attempt["openPairedClaims"] = earlier_stops(root, directory, change_path, raw, receipt["sourceCommit"])
                if first_useful is None:
                    first_useful = receipt["finishedAt"]
                continue
        if observations or withheld:
            task = route_task(plan, handoff)
            originals = original_jars(handoff, task)
            changes = load(out / "fresh-builds.json") if raw.get("freshBuilds") else []
            dependencies = {}
            registered = scoped_runtime(root, pinned_runtime(root, plan), task, originals, dependencies=dependencies)
            verify_public_runtime(registered, runtime, changes)
            for name, deploy in runtime["deployments"].items():
                for side, names in deploy["classpath"].items():
                    order = [{"file": n, "sha256": runtime["sha256"][n]} for n in names]
                    if order != raw["classpath"][name][side]:
                        raise Problem("recorded runtime order differs from the executed classpath")
                    previous = {r["name"]: r for r in originals[side]}
                    for c in (c for c in changes if c["side"] == side):
                        old = previous[c["jar"]]
                        if old["sha256"] != c["setupSha256"] or old["changedClasses"] != c["changedClasses"]:
                            raise Problem("fresh-build attestation differs from setup")
                    executed = {c["jar"]: c["executedSha256"] for c in changes if c["side"] == side}
                    support = {}
                    for cls, position in deploy["providers"].items():
                        provider = order[position]
                        dependency = dependencies.get((name, side, provider["file"]))
                        if dependency is not None:
                            if dependency.get("inPlaceOf") or provider["sha256"] != dependency["sha256"]:
                                raise Problem(f"{cls}: supporting provider differs from the original dependency")
                            support[cls] = dependency
                            continue
                        jar = Path(provider["file"]).name
                        if jar not in previous or provider["sha256"] != executed.get(jar, previous[jar]["sha256"]):
                            raise Problem("the observed public provider is not the setup-bound original")
                    if support:
                        questions = (registration or load(asset / "comparison.json"))["questions"]
                        verify_supporting_providers(root, task, receipt, plan["route"].get("provider"), deploy,
                                                    [q for q in questions if q.get("deployment", name) == name], support)
            if changes:
                evidence_path = relative(out / "fresh-builds.json", directory)
                fresh_builds.append(evidence_path)
                member_summaries[evidence_path] = [
                    f"{c['side']} {c['jar']}: {describe_members(c.get('memberChanges'))}"
                    + (" Bound to setup's archive at the level of its entries." if c.get("level") == "entries" else "") for c in changes
                ]
            if observations and change_path.is_file():
                next_pairs = paired_claims(root, change_path, directory, plan, raw, observations, registration)
                attempt["openPairedClaims"] = {k: v for k, v in next_pairs.items() if v["status"] == "open"}
                for ident, answer in next_pairs.items():
                    previous = paired.get(ident)
                    if previous and previous["status"] != "open":
                        if answer["status"] not in (previous["status"], "open"):
                            raise Problem("two completed attempts disagree on the registered paired claim")
                    else:
                        paired[ident] = answer
        if raw.get("inventory"):
            inventory = {**load(out / "inventory.json"), "receipt": relative(out / "inventory.json", directory)}
        if worker_schedule:
            _, producers = project_schedule_cover.validate_worker_registration(root, directory, plan)
            project_schedule_cover.check_execution_completeness(raw["rows"], producers, blocked, plan["revisions"])
            if withheld != project_schedule_cover.all_finite_withheld(producers, gate):
                raise Problem("withheld finite questions differ from the independent schedule admission")
        kinds = {}
        for row in raw["rows"]:
            key = (row["claim"], row["side"])
            if key in kinds and kinds[key] != row["kind"]:
                raise Problem(f"successful attempts disagree on {key}")
            kinds[key] = row["kind"]
            if row["claim"] in blocked:
                answer = {**row, "conclusion": "withheld at admission", "admissionReceipt": attempt["evidence"]}
            elif row["kind"] == "finite" and row["side"] in ops:
                stop = ops[row["side"]]
                answer = {"claim":row["claim"],"side":row["side"],"kind":"open","conclusion":"operational failure",
                          "blocker":stop["exception"],"receipt":stop["evidence"]}
            elif row["kind"] == "target":
                answer = verify_target(directory, row, plan, handoff, job)
            elif row["kind"] == "caller-target":
                from project_caller_qualification import qualify
                previous = conclusions.get((row["claim"], row["side"]))
                answer = qualify(root, directory, row, plan, handoff, raw, attempt, attempts, previous)
            elif row["kind"] == "finite":
                answer = finite(directory, row, plan, raw, observations, runtime=runtime)
            elif row["kind"] == "schedule-cover":
                # every schedule of a registered scenario on the original classes, read again from its run records
                answer = project_schedule_cover.qualify(
                    root,
                    directory,
                    row,
                    plan,
                    raw,
                    out,
                    evidence=evidence,
                    collector_case=source_case,
                    source_commit=receipt["sourceCommit"],
                    handoff=handoff,
                )
            elif row["kind"] == "qualified-formal":
                import project_formal_predicate
                answer = project_formal_predicate.qualify_review(root, directory, row, plan, handoff, raw, receipt, out)
            else:
                answer = {**row, "conclusion": "open"}
                formal = plan.get("route", {}).get("formalAttempt", {})
                if row["claim"] == formal.get("claim") and "replay" in formal:
                    direct_path = within(directory, row["receipt"])
                    if direct_path.parent != out:
                        raise Problem("the native attempt is outside this project execution")
                    direct = load(direct_path)
                    readbacks = direct.get("jvmReadbacks", [])
                    if ([r["args"] for r in readbacks] != formal["replay"]["inputs"] or not readbacks
                            or any(type(r["value"]) != bool for r in readbacks)
                            or direct["classpath"] != raw["classpath"]["pins"][row["side"]]
                            or not direct.get("callerClassSha256") or formal["assert"] != "result"):
                        raise Problem("boolean JVM readbacks do not match the registered inputs and classpath")
                    witnesses = [r["args"] for r in readbacks if not r["value"]]
                    answer.update(kind="finite original JVM", conclusion="refuted by original JVM" if witnesses else
                                  "matched on every replayed input", witnesses=witnesses, observations=readbacks,
                                  formalConclusion="open", checkerBlocker=row["blocker"])
                    answer.pop("blocker", None)
            key = answer["claim"], answer["side"]
            conclusions[key] = select_side(conclusions.get(key), answer, attempt)
            if answer["kind"] != "open" and first_useful is None:
                first_useful = receipt["finishedAt"]
    claims = []
    for claim in plan["claims"]:
        sides = {}
        for side in ("parent", "fix"):
            sides[side] = conclusions.get((claim["id"], side)) or {"kind": "open", "conclusion": "open",
                "blocker": claim.get("blocker") or plan.get("blocker") or (attempts[-1].get("blocker") if attempts else None)
                           or "prepare and run the registered claim on its original deployment"}
        claims.append({**claim, "sides": sides, **({"paired": paired[claim["id"]]} if claim["id"] in paired else {})})
    totals = Counter(s["kind"] for c in claims for s in c["sides"].values())
    caller_targets = Counter(s["targetQualification"]["status"] for c in claims for s in c["sides"].values()
                             if s.get("targetQualification"))
    elapsed = (datetime.fromisoformat(first_useful) - datetime.fromisoformat(pair["submittedAt"])).total_seconds() if first_useful else None
    state = "waiting for jobs" if pending else "reported"
    if attempts and attempts[-1].get("previousRegistration") and not pending:
        state = "awaiting verification job"
    if not history and not plan.get("blocker") and not all(c.get("blocker") for c in claims):
        state = "awaiting verification job" if handoff else "awaiting setup"
    return {"schema": "project-pr-review/v1", "workflow": "Proof Workflow", "url": pair["url"], "kind": pair["kind"],
            "summary": plan["summary"], "revisions": plan["revisions"], "compare": pair["compare"],
            "submittedHead": pair["submittedHead"], "targetTip": pair["targetTip"], "previousReport": pair.get("previousReport"),
            "state": state, "claims": claims, "attempts": attempts, "freshBuilds": fresh_builds, "jarComparisons": member_summaries,
            **({"setupRecord": relative(root / pair["setup"]["record"], directory)}
               if not handoff and pair.get("setup", {}).get("record") and (root / pair["setup"]["record"]).is_file() else {}),
            "setup": handoff and {"lock": handoff["lock"], "jdk": handoff["jdk"], "tasks": [
                {k: t[k] for k in ("task", "level", "receipt", "job", "jobStatus", "conditions","testScope") if k in t} for t in handoff["tasks"]],
                # The plan's tasks this setup serves under another name, as it recorded them (`jobs/setup.py map`).
                **({"serves": handoff["serves"]} if handoff.get("serves") else {})},
            "preservation": {"controls": [c["id"] for c in claims if c["role"].lower() == "control"],
                "unexpectedDifferences": [c["id"] for c in claims if any(s["conclusion"] == "unexpected difference" for s in c["sides"].values())],
                "contradictedProperties": [c["id"] for c in claims if any(s["conclusion"] == "refuted by original JVM" for s in c["sides"].values())],
                "changedMethodDenominator": inventory and inventory.get("denominator"), "inventory": inventory,
                "untiedChanges": inventory.get("changedMethods", []) if inventory else None},
            "metrics": {"sideConclusions": dict(totals), "timeToFirstUsefulSeconds": elapsed, "maintainerQuestions": len(plan.get("questions", [])),
                        **({"callerTargetConclusions": dict(caller_targets)} if caller_targets else {}),
                        "openFormalSides": sum(s.get("formalConclusion") == "open" or
                                               (c["role"] == "Formal obligation" and s["kind"] == "open")
                                               for c in claims for s in c["sides"].values())},
            "questions": plan.get("questions", []), "priorWork": plan.get("priorWork")}


def setup_mappings(review):
    """The lines a review says of a setup that serves a task of the plan under another name (`jobs/setup.py map`):
    which task serves which, who said so and why. The gate held the serving task's own receipt to the plan's role."""
    serves = (review.get("setup") or {}).get("serves") or []
    if not serves:
        return []
    return ["**Tasks served under another name**", "",
            *(f"- The plan's task `{m.get('planTask')}` is served by the setup's `{m.get('task')}`, whose receipt meets what the plan's role needs. "
              f"Mapped by {m.get('by')}" + (f", {m['at']}" if m.get("at") else "") + f": {m.get('why')}"
              + (f" (mapping record `{m['event'][:12]}`)" if m.get("event") else "") for m in serves), ""]


def plan_revisions(review):
    """The lines a review says of the plan it follows, where a later phase revised the plan the generate stage froze
    (project_plan.py): which revision is in force, and each revision with who made it, what it changed and why. A
    revision of a prediction, a control, the question or how a claim is checked that was made after results for it
    were collected says so."""
    state = review.get("planRevision")
    if not state:
        return []
    lines = [f"**Plan in force: revision {state['revision']}** of the plan the generate stage froze. "
             "[Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)", ""]
    for r in state["revisions"]:
        label = (" **Made after results were collected** for what it registers (" + ", ".join(f"`{run}`" for run in r["evidenceSeen"])
                 + "): an attempt made under an earlier plan is listed under Execution, graded against the plan it ran under where it "
                   "recorded finite observations.") if r.get("afterEvidence") else ""
        lines.append(f"- Revision {r['revision']}, by the {r['by']['phase']} phase (`{r['by']['run']}`), {r['at']}: {r['what']} Why: {r['why']} "
                     f"Changes: {', '.join(r['kinds'])}.{label} [Record](plan-revisions/{r['revision']}.json)")
    return [*lines, ""]


def render(review, directory=Path(".")):
    """The review's page. Its first lines, after the summary, say what the review found wrong (review_findings.py):
    what the change altered that the review registered as a defect, what the fix side did that no prediction
    expected, what the pull request left in place; then the pull request's own question, worded as the comparison
    it is ("the bug reproduced on the parent, and the fix holds on the merge", where the page said "refuted" until
    2026-12-04). What a claim covers and what stays open are as they were. A page published before then takes the
    same first lines from review_findings.with_first_lines, which changes nothing else of it."""
    if review.get("reuse"):
        return project_assessment.render(review, directory) + "".join(
            f"\n{line}" for line in [*QUALIFIERS["firstEvidence"].render(review.get("firstEvidence")), *plan_revisions(review)])
    if review.get("sourceEvidence"):
        rendered = project_routing.render_source(review)
        if stop := review.get("firstPublicationStop"):
            rendered += f"\nAn earlier delivery stopped here. {stop['reason']} [First stop]({stop['receipt']})\n"
        return rendered
    primary = next((c for c in review["claims"] if c["role"].lower() == "intent"), None)
    lines = ["# Proof Workflow review", "", review["summary"], ""]
    own = review_findings.own_question(review)
    lines += review_findings.headline(review)
    consumer_lines = QUALIFIERS["consumer"].render
    lines += consumer_lines(review.get("consumerEvidence"))
    lines += QUALIFIERS["firstEvidence"].render(review.get("firstEvidence"))
    lines += QUALIFIERS["finiteDomains"].render(review.get("finiteDomains"))
    if review.get("previousAssessment"):
        lines += [f"[Previous assessment]({review['previousAssessment']})", ""]
    if own and not review.get("qualifiedQuestions"):
        lines += [f"**Primary intent — {own}.**", ""]
    if review.get("qualifiedQuestions"):
        scope = review["limitation"]
        retries = [(side, result["targetQualification"]) for claim in review["claims"]
                   for side, result in claim["sides"].items() if result.get("targetQualification", {}).get("previousBounds")]
        if retries:
            proof = retries[0][1]
            scope = (f"The strict caller target used unwind {proof['bounds']['unwind']} after the earlier attempt "
                     f"at {proof['previousBounds']['unwind']}. "
                     + " · ".join(f"[{side} {p['status']}]({p['receipt']})" for side, p in retries)
                     + " · [Original plan and scope](plan.json)")
        lines += [f"**Primary intent — {own or review['primaryOutcome']}.** {scope}", "",
                  "| Subject | Registered method |", "|---|---|"]
        lines += [f"| {r['subject']} | {r['method']} |" for r in review["routing"]["rows"]]
        lines += ["", "[Pinned source and consumers](routing.json)", ""]
        blocked = review.get("environmentAdmission", {}).get("blocked", {})
        if blocked:
            lines += ["**Withheld at admission**", ""]
            for claim in review["claims"]:
                if claim["id"] in blocked:
                    path = next((s["admissionReceipt"] for s in claim["sides"].values() if s.get("admissionReceipt")), "handoff.json")
                    lines.append(f"- `{claim['id']}` · {blocked[claim['id']]}. [Admission decision]({path})")
            lines.append("")
    lines += setup_conditions(review, directory)
    from project_assessment import protocol_lines
    if model := protocol_lines(review):
        lines += [*model, ""]
    if transfer := review.get("conditionalFrameTransfer"):
        frame_lines = QUALIFIERS["frameQuestion"].render
        lines += frame_lines(transfer)
    if histories := review.get("permissionHistories"):
        history_lines = QUALIFIERS["permissionHistory"].render
        lines += history_lines(histories)
        if review.get("subjectIndex"):
            lines += [f"[Claims and evidence by changed subject]({review['subjectIndex']})", ""]
    lines += setup_mappings(review)
    lines += plan_revisions(review)
    if review.get("questions"):
        lines += ["## Maintainer input", ""]
        for question in review["questions"]:
            lines.append("- " + (question["question"] if isinstance(question, dict) else question))
        lines.append("")
    if primary:
        labels = {"parent": "Parent", "fix": "Landed revision" if review["kind"] == "landed" else "Submitted revision"}
        for side, row in primary["sides"].items():
            label = f"{labels[side]} `{review['revisions'][side][:12]}`"
            if row["kind"] == "qualified counterexample":
                witness = next(iter(row.get("witness") or []), {})
                lines.append(f"**{label}.** The checker found a counterexample at `{witness.get('input', 'the recorded input')}`. "
                             "The original JVM reproduced it.")
            elif row["kind"] == "formal proof":
                lines.append(f"**{label}.** The strict {row['engine']} checker established the property for "
                             f"`{row['assume']}`. {primary['domain']}")
            elif row.get("scheduleCover") and row["kind"] != "open":
                import project_schedule_cover
                lines.append(f"**{label}.** {project_schedule_cover.sentence(row)}")
            elif row.get("qualificationSummary"):
                lines.append(f"**{label}.** {row['qualificationSummary']}")
            elif "observation" in row:
                qualified = next((q for q in review.get("qualifiedQuestions", []) if q["id"] == primary["id"]), {})
                finite_verdict = qualified.get("sides", {}).get(side, {}).get("finiteVerdict")
                conclusion = f"The registered finite prediction was {finite_verdict}. " if finite_verdict else ""
                lines.append(f"**{label}.** {conclusion}The original JVM observation was `{json.dumps(row['observation'], ensure_ascii=False)}`.")
            else:
                offer = (f" A retry at unwind {row['offeredBounds']['unwind']} covers the exhausted unwinding."
                         if row.get("offeredBounds") else "")
                lines.append(f"**{label}.** Open. {row.get('blocker', '')}{offer}")
            lines.append("")
    if extra := review.get("runtimeSetup"):
        lines += [f"The additional runtime on both original revisions passed its offline setup operation "
                  f"`{extra['key'][:12]}`. [Runtime setup and artifact digests]({extra['record']})", ""]
    setup_link = (" · [Setup and original bytes](handoff.json)" if review.get("setup") else
                  f" · [Recorded setup]({review['setupRecord']})" if review.get("setupRecord") else "")
    lines += [
             f"[{review['kind'].capitalize()} comparison]({review['compare']}) · [Submitted PR]({review['url']}) · "
             "[Registered plan](plan.json)" + setup_link, "", "## Caller claims", ""]
    for claim in review["claims"]:
        lines += [f"### {claim['role']} · {claim['id']}", ""]
        details = [claim["statement"], claim["domain"], claim["basis"]]
        if review.get("firstEvidence"):
            details = list(dict.fromkeys(d for d in details if d != claim.get("falsifier")))
        for detail in details:
            lines += [detail,""]
        if claim.get("falsifier"):
            lines += [f"Falsifier — {claim['falsifier']}", ""]
        if challenge := claim.get("observerChallenge"):
            lines += [f"Alternative implementation — {challenge['alternative']}", "",
                      f"Distinguishing public observation — {challenge['observation']}", "",
                      f"Independent control — {challenge['independentControl']}", ""]
            if challenge.get("remainingQuestion"):
                lines += [f"Remaining central question — {challenge['remainingQuestion']}", ""]
        if claim.get("control"):
            lines += [f"Independent control — {claim['control']}", ""]
        if paired := claim.get("paired"):
            stop = f" First unresolved operation — {paired['firstOperation']}." if paired.get("firstOperation") else ""
            lines += [f"The change plan reports **{paired['status']}** for this enumerated pair of caller histories.{stop} "
                      f"[Qualification receipt]({paired['receipt']}) · [Change plan]({paired['changePlan']})", ""]
        for side, row in claim["sides"].items():
            detail = row.get("blocker")
            if "observation" in row:
                detail = json.dumps(row["observation"], ensure_ascii=False)
            message = f"- **{side}** · {row['kind']} · {row['conclusion']}."
            if detail:
                message += " " + detail
            if row.get("scheduleCover") and row["kind"] != "open":
                import project_schedule_cover
                cover = row["scheduleCover"]
                message += (f" {project_schedule_cover.sentence(row)} Predicted: {cover['predicted']}. Original archive SHA-256 "
                            + ", ".join(f"`{item['sha256']}`" for item in cover["originals"]) + f". [Exploration receipt]({row['receipt']})")
            if row.get("bounds"):
                message += f" Assumption `{row['assume']}`, assertion `{row['assert']}`, bounds `{json.dumps(row['bounds'])}`."
                message += " Original JAR SHA-256 " + ", ".join(f"`{sha}`" for sha in row["bytecode"]) + "."
            if row.get("observations"):
                message += f" {len(row['observations'])} direct predicate readbacks."
                if row["witnesses"]:
                    message += " Violating input(s) " + ", ".join(" ".join(a) for a in row["witnesses"]) + "."
                if proof := row.get("targetQualification"):
                    message += (f" The strict native target is **{proof['status']}** under `{proof['assume']}` "
                                f"on {proof['jdk']}. [Qualified target receipt]({proof['receipt']})")
                    if prior := proof.get("previousBounds"):
                        message += (f" The retry used unwind {proof['bounds']['unwind']} and array bound "
                                    f"{proof['bounds']['maxArrayLength']}. "
                                    f"[Earlier attempt at unwind {prior['unwind']}]({proof['previousReceipt']})")
                    if proof.get("firstOperation"):
                        message += f" First unresolved operation — {proof['firstOperation']}."
                elif sq := row.get("selectorQualification"):
                    ctrl_field = sq["independentControl"].get("agreeField") or sq["independentControl"].get("field")
                    message += (
                        f" {sq['summary']} Native checker grade `{sq['nativeGrade']}` "
                        f"(`{sq['batchMode']}` batch, false-control witness `{sq['falseControlWitness']}`). "
                        f"Independent control `{sq['independentControl']['class']}` (`{ctrl_field}`) "
                        f"agreed on all {sq['selectorCount']} selector(s). "
                        f"[Direct replay]({sq['replayReceipt']}) · "
                        f"[Independent control]({sq['controlReceipt']}) · "
                        f"[Native batch]({sq['nativeReceipt']})"
                    )
                    if row.get("formalConclusion") == "open":
                        message += f" The strict checker remains open at `{row['checkerBlocker']}`."
                else:
                    message += f" The strict checker remains open at `{row['checkerBlocker']}`."
                    if offer := row.get("offeredBounds"):
                        # The first stop was an exhausted unwinding with a constant trip count (project_worker.offered_retry).
                        message += (f" Its first stop is an exhausted unwinding that unwind {offer['unwind']} covers: a "
                                    "`project-caller-target/v2` registration can take that bound.")
            if row.get("receipt"):
                message += f" [Evidence]({row['receipt']})"
            if row.get("stageReceipt") and row["stageReceipt"] != row.get("receipt"):
                message += f" [Stage record]({row['stageReceipt']})"
            if row.get("admissionReceipt"):
                message += f" [Admission decision]({row['admissionReceipt']})"
            if row.get("correspondence"):
                message += f" [Adapter correspondence]({row['correspondence']})"
            lines.append(message)
        lines.append("")
    coverage = review["preservation"]
    lines += ["## Preservation and coverage", "", "Registered controls include " + (", ".join(coverage["controls"]) or "no explicit control") + ".",
              "", f"The finite observations recorded {len(coverage['unexpectedDifferences'])} unexpected differences."]
    if coverage.get("contradictedProperties"):
        lines += ["", "Direct JVM counterexamples refuted the proposed property " + ", ".join(coverage["contradictedProperties"]) + "."]
    if coverage["changedMethodDenominator"] is None:
        lines += ["", "The changed-method denominator is unknown."]
        if coverage.get("inventory"):
            lines += ["", f"The inventory lists {len(coverage['untiedChanges'] or [])} changed method(s) without a method-level "
                      f"observation. [Bytecode coverage]({coverage['inventory']['receipt']})"]
    else:
        lines += ["", f"The original classpath inventory found {coverage['changedMethodDenominator']} changed method(s). "
                  f"{len(coverage['untiedChanges'])} lack a method-level observation. [Changed methods]({coverage['inventory']['receipt']})"]
    lines += ["", "## Execution", "", f"{len(review['attempts'])} job attempt(s). {review['metrics']['maintainerQuestions']} maintainer question(s)."]
    if review.get("originalDeployment"):
        lines += ["", f"[Setup-bound original artifacts in launch order, JDK and task receipt]({review['originalDeployment']})"]
    if review.get("originalDeploymentBlocker"):
        lines += ["", "Original deployment remains open. " + review["originalDeploymentBlocker"]]
    if review["metrics"]["timeToFirstUsefulSeconds"] is not None:
        lines.append(f"The first useful job result arrived {review['metrics']['timeToFirstUsefulSeconds'] / 60:.1f} minutes after submission.")
    for attempt in review["attempts"]:
        if why := attempt.get("blocker"):
            lines += ["", f"Earlier stop in `{attempt['job']}`. {why}"]
        if attempt.get("previousRegistration") and attempt.get("evidence"):
            lines += ["", f"Attempt `{attempt['job']}` used an earlier registration. "
                      f"[Original execution]({attempt['evidence']})"]
        lines += graded_lines(attempt)
        if took := attempt.get("reusedObservations"):
            lines += ["", f"Attempt `{attempt['job']}` ran no JVM history again: its observations are those of "
                      f"`{took['measuredBy']}`, taken by digest under the same measurement key (`{took['key'][:12]}`)."]
        if attempt.get("firstStopReceipt"):
            lines += ["", f"[First failed operation]({attempt['firstStopReceipt']})"]
        for target in attempt.get("openTargets", []):
            lines += ["", " ".join(filter(None, (
                f"Attempt `{attempt['job']}` left `{target['claim']}` on {target['side']} open.", target.get("blocker"),
                f"[Checker receipt]({target['receipt']})" if target.get("receipt") else None)))]
        if attempt.get("openPairedClaims"):
            first = next(iter(attempt["openPairedClaims"].values()))
            lines += ["", f"The change-plan attempt `{attempt['job']}` first stopped at {first['firstOperation']}. "
                      f"[Original receipt]({first['receipt']})"]
        elif attempt.get("changePlan"):
            lines += ["", f"[Change-plan attempt {attempt['job']}]({attempt['changePlan']})"]
        if attempt.get("specification"):
            lines += ["", f"[`{attempt['job']}` job specification]({attempt['specification']})"]
    for path in review.get("freshBuilds", []):
        lines += ["", f"The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences]({path})"]
        summaries = review.get("jarComparisons", {}).get(path)
        lines.append("")
        lines.extend(f"- {detail}" for detail in summaries or [describe_members(None)])
    if limitation := review.get("setupLimitation"):
        lines += ["", "## Setup limitation", "", limitation["operation"], ""]
        lines.extend(f"- [{item['title']}]({item['path']})" for item in limitation["receipts"])
    if original := review.get("originalSetup"):
        lines += ["", f"The supplemental build uses the same revision pair as the "
                  f"[original input lock]({original['lock']}). [Original setup record]({original['record']})"]
    for attempt in review["attempts"]:
        stop = next((s for s in attempt.get("openPairedClaims", {}).values()
                     if s.get("stoppedAt") == "parent prediction"), None)
        if stop:
            lines += ["", "## Paired-check limitation", "",
                      "The change plan requires the original parent to satisfy its frozen prediction before it can "
                      "qualify the change. The independent caller confirmed the differing parent result in this attempt. "
                      f"[First operation and receipt]({stop['receipt']})"]
            break
    for attempt in reversed(review["attempts"]):
        if attempt.get("status") == "passed" and attempt.get("evidence"):
            lines += ["", f"[Execution record and original classpath]({attempt['evidence']})"]
            break
    if prior := review.get("priorWork"):
        # A generated plan may hold its prior work as a record (a path, a revision, a digest, a sentence): the page
        # then says each field, in the plan's order. Until 2026-12-08 a record here ended the rendering.
        lines += ["", prior if isinstance(prior, str) else
                  " ".join(f"{key}: {str(value).rstrip('.')}." for key, value in prior.items()) if isinstance(prior, dict) else str(prior)]
    if notes := review.get("evidenceNotes"):
        lines += ["", f"[Original obligations, independent controls and supporting receipts]({notes['path']})"]
    lines += ["", "[Job states, qualified conclusions and reproduction details](review.json)"]
    return "\n".join(lines) + "\n"


def publication_lock(root, pair):
    from assembly_records import collector_lock
    return collector_lock(root / "verification/.state/project-reviews" / digest(str(folder(pair)).encode()))


def published_scope(directory, pair):
    """A finished source review can be delivered again using its local registration and handoff."""
    if not all((directory / name).is_file() for name in ("review.json", "review.md", "admission.json", "handoff.json", "plan.json")):
        return False
    review = load(directory / "review.json")
    admission = load(directory / "admission.json")
    handoff = load(directory / "handoff.json")
    plan = registered_plan(directory, pair)
    return matches_source_handoff(pair, review, admission, handoff, plan, digest((directory / "plan.json").read_bytes()))


def matches_source_handoff(pair, review, admission, handoff, plan, plan_sha256):
    """Verify the same publication identities from disk or from an immutable Git tree."""
    return (review.get("state") == "reported" and review.get("assessment") == pair.get("assessment")
            and review.get("revisions") == plan["revisions"] and review.get("url") == pair["url"]
            and review.get("sourceEvidence") == handoff and plan["route"]["kind"] == "pinned-source"
            and admission["routingSha256"] == handoff["routingSha256"] == pair["routingSha256"]
            and admission["planSha256"] == project_routing.digest(plan)
            and review.get("planSha256") == plan_sha256
            and admission["handoffSha256"] == project_routing.digest(handoff))


def record_publication_stop(root, pair, reason):
    """Publish a first blocker, or keep an already published review if another delivery failed."""
    directory = root / folder(pair)
    with publication_lock(root, pair):
        path = directory / "review.json"
        prior = load(path) if path.is_file() else {}
        if prior.get("state") in ("reported", "waiting for jobs"):
            if (prior.get("url") != pair["url"] or prior.get("assessment") != pair.get("assessment")
                    or prior.get("revisions") != {"parent": pair.get("before"), "fix": pair.get("after")}
                    or (pair.get("routingSha256") or prior.get("planSha256"))
                    and prior.get("planSha256") != digest((directory / "plan.json").read_bytes())):
                raise Problem("the published review belongs to another assessment")
            return False
        why = public_reason(reason)
        prior_stop = prior.get("firstBlocker") or why
        record = {"schema": "project-pr-review/v1", "state": "blocked", "url": pair["url"],
                  "assessment": pair.get("assessment"), "firstBlocker": prior_stop, "currentBlocker": why,
                  "routingSha256": pair.get("routingSha256"), "reuseFrom": pair.get("reuseFrom")}
        if "before" in pair:
            record["revisions"] = {"parent": pair["before"], "fix": pair["after"]}
        elif pair.get("requestedRevisions"):
            record["requestedRevisions"] = pair["requestedRevisions"]
        write(path, record)
        first = directory / "first-publication-stop.json"
        if not first.is_file():
            import immutable
            immutable.publish(first, immutable.encoded(record))
        details = f"\n\nThe first delivery stopped here. {prior_stop}" if why != prior_stop else ""
        atomic_text(directory / "review.md", f"# Proof Workflow review\n\n{pair['url']}\n\n{why}{details}\n")
        return True


def publish(root, pair, view):
    from writer_workspace import configured
    if authority := configured(root):
        import sync
        import writer_reviews
        services = sync.services()
        if services.repo.REPO.resolve() != root.resolve():
            raise Problem("review publication needs the tools of the integration checkout")
        return writer_reviews.publish(services, authority, pair, view)
    if not pair.get("routingSha256"):
        return publish_current(root, pair, view)
    with publication_lock(root, pair):
        return publish_current(root, pair, view)


def publish_current(root, pair, view):
    import os
    import tempfile
    import review_preparation
    scratch = Path(os.environ["TMPDIR"]) if os.environ.get("TMPDIR") else Path(
        os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "in-the-loop/review-preparation"
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="prepare-project-review-", dir=scratch) as tmp:
        work = Path(tmp)
        frozen = review_preparation.freeze(root, pair, view, work / "input")
        stage = work / "candidate"
        result, manifest = review_preparation.prepare(frozen, stage)
        review_preparation.install(root, pair, stage, manifest)
        return result


def _runtime_projection(root, pair, plan, view):
    from review_preparation import runtime_descriptor, runtime_paths

    extra = runtime_descriptor(root, pair, plan)
    job = next((j for j in view["jobs"] if j["id"] == extra["job"]), {})
    prior = runtime_paths(pair, plan)
    resolution = JobOutput(root, extra["job"], None if prior else job.get("result"))
    public = resolution.output(extra["receipt"])
    if digest(public) != extra["sha256"]:
        raise Problem("additional runtime receipt differs from the frozen registration")
    receipt = json.loads(public)
    subject = receipt["operation"]["describes"]
    if (job_setup.shows_ready(receipt, extra["key"], "builds") or subject["revisions"] != plan["revisions"]
            or subject["case"] != pair["setup"]["case"] or receipt["resolvedBy"]["job"] != extra["job"]):
        raise Problem("additional runtime receipt does not qualify this comparison")
    projection = {**extra, "jobReceiptSha256": digest(resolution.raw), "case": subject["case"],
                  "revisions": subject["revisions"], "level": receipt["level"], "state": receipt["state"],
                  "lock": receipt["lock"], "outputs": receipt["offline"]["outputs"]}
    if prior:
        if (resolution.receipt.get("status") != "passed" or receipt["state"] != "ready"
                or projection != load(within(root, str(prior[1])))):
            raise Problem("supplemental runtime differs from the original verified projection")
    return projection


def _write_review_record(path, record):
    # A verified historical review may use a different JSON member order.
    if path.is_file() and json.dumps(load(path), sort_keys=True) == json.dumps(record, sort_keys=True):
        return
    write(path, record)


def render_candidate(root, pair, view, *, runtime_root=None):
    directory = root / folder(pair)
    if load(directory / "plan.json").get("route", {}).get("kind") == "lean-kernel":
        import project_lean
        plan = registered_plan(directory, pair)
        review = project_lean.prepare(root, pair, plan, view)
        write(directory / "review.json", review)
        atomic_text(directory / "review.md", project_lean.render(review))
        return review
    review = collect(root, pair, view)
    plan = load(directory / "plan.json")
    import project_plan
    # A registration is labelled by what the publisher knows was collected before it, whatever the workspace the
    # revision was made in held (project_plan.labelled_at_publication).
    revised = project_plan.labelled_at_publication(directory, project_plan.in_force(directory), review.get("attempts") or [])
    if revised["revision"]:
        # The review follows the plan's latest revision and names it; the frozen plan and each revision stay beside it.
        review["planRevision"] = revised
    if pair.get("routingSha256"):
        review["planSha256"] = digest((directory / "plan.json").read_bytes())
        review["assessment"] = pair.get("assessment")
        first = directory / "first-publication-stop.json"
        if not first.is_file() and pair.get("discoveryStop"):
            first = within(root, pair["discoveryStop"])
        if first.is_file():
            stop = load(first)
            if stop.get("url") != pair["url"] or stop.get("assessment") != pair.get("assessment"):
                raise Problem("the first publication stop belongs to another assessment")
            review["firstPublicationStop"] = {"receipt": relative(first, directory), "sha256": digest(first.read_bytes()),
                                              "reason": stop["firstBlocker"]}
        if pair.get("previousReport") and not review.get("reuse") and not review.get("sourceEvidence"):
            review["previousAssessment"] = relative(within(root,pair["previousReport"]),directory)

    if (directory / "handoff.json").is_file():
        original = load(directory / "handoff.json").get("originalSetup")
        if original:
            path = within(root, original["lock"])
            if digest(path.read_bytes()) != original["lockSha256"]:
                raise Problem("the original input lock differs from the supplemental handoff")
            review["originalSetup"] = {**original, "record": relative(within(root, original["record"]), directory),
                                       "lock": relative(path, directory)}
    runtime = plan.get("route", {}).get("runtimeReceipt")
    record = _write_review_record if isinstance(runtime, str) else write
    if runtime is not None:
        projection = _runtime_projection(runtime_root or root, pair, plan, view)
        record(directory / "runtime-setup.json", projection)
        review["runtimeSetup"] = {"key": projection["key"], "record": "runtime-setup.json"}
    if limitation := plan.get("setupLimitation"):
        refs = []
        for item in limitation.get("receipts", []):
            path = within(root, item["path"])
            if not path.is_file():
                raise Problem("the setup limitation references a missing receipt")
            refs.append({"title": item["title"], "path": relative(path, directory), "sha256": digest(path.read_bytes())})
        review["setupLimitation"] = {"operation": limitation["operation"], "receipts": refs}
    if review["setup"] and plan.get("route"):
        try:
            order = ordered_inputs(root, pair, plan, load(directory / "handoff.json"))
        except (FileNotFoundError, KeyError, Problem) as exc:
            if any(s["kind"] != "open" for c in review["claims"] for s in c["sides"].values()):
                raise
            review["originalDeploymentBlocker"] = str(exc)
        else:
            write(directory / "original-deployment.json", order)
            review["originalDeployment"] = "original-deployment.json"
    notes = within(directory, "evidence-notes.md")
    if notes.is_file():
        review["evidenceNotes"] = {"path": notes.name, "sha256": digest(notes.read_bytes())}
    if pair.get("routingSha256") and not review.get("reuse") and not review.get("sourceEvidence"):
        routing = project_routing.checked(directory, pair)
        review.update(project_assessment.live_summary(review, routing))
        if (directory/"handoff.json").is_file() and plan.get("environments"):
            import project_environment
            review["environmentAdmission"] = project_environment.admission(root,pair,plan,load(directory/"handoff.json"))
        if pair.get("assessment") and (directory / "protocol-question.json").is_file():
            from project_protocol import attach
            allowed = review.get("environmentAdmission", {}).get("eligible", [])
            route = plan["route"]
            review["metrics"]["proofAdmissions"] = int(bool(allowed) and (
                route["kind"] == "numbered-target" or (route.get("formalAttempt") or {}).get("claim") in allowed))
            attach(root, pair, review, view)
        review["limitation"] = next(iter(plan.get("limitations", [])),
                                   next((q["firstOperation"] for q in review["qualifiedQuestions"] if q["firstOperation"]),
                                        "The evidence covers the registered inputs and environments."))
    # What the review found, each finding with the id it keeps however often the review is published. The list of
    # candidates for the register of upstream defects reads the claims themselves and comes to the same findings
    # (review_candidates.py): these are the record's own copy, for a reader of the record alone.
    attach_consumer = QUALIFIERS["consumer"].attach
    attach_consumer(root, pair, review, view)
    if plan.get("firstEvidence"):
        QUALIFIERS["firstEvidence"].attach(root, pair, review, view)
    if plan.get("finiteDomains"):
        QUALIFIERS["finiteDomains"].attach(root,pair,review,view)
    if plan.get("route", {}).get("frameQuestion") and review.get("qualifiedQuestions"):
        attach_frame_transfer = QUALIFIERS["frameQuestion"].attach
        attach_frame_transfer(root, pair, review, view)
    if plan.get("route", {}).get("permissionHistory") and review.get("qualifiedQuestions"):
        attach_histories = QUALIFIERS["permissionHistory"].attach
        attach_histories(root, pair, review, view)
        review["subjectIndex"] = "subject-evidence.json"
        write(directory / review["subjectIndex"], project_assessment.subject_evidence(directory, review["routing"], review))
    if pair.get("routingSha256"):
        prior = load(directory / "review.json") if (directory / "review.json").is_file() else {}
        if prior.get("planSha256") == review["planSha256"] and prior.get("assessment") == review["assessment"]:
            def attempts(report):
                return (report.get("attempts", []) + report.get("bytecodeInspection", {}).get("attempts", [])
                        + report.get("protocolModel", {}).get("attempts", [])
                        + [a for group in report.get("linkedCallers", []) for a in group["attempts"]])
            current = {a["job"]: a.get("receiptSha256") for a in attempts(review)}
            if any(a.get("receiptSha256") and current.get(a["job"]) != a["receiptSha256"] for a in attempts(prior)):
                raise Problem("the collector view predates a published receipt for this assessment")

    review["findings"] = review_findings.findings(review)
    record(directory / "review.json", review)
    atomic_text(directory / "review.md", render(review, directory.relative_to(root)))
    return review
