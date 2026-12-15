"""Check the prepared environment for each registered role before admitting an executable claim."""
from pathlib import Path

import project_pr
import project_routing
from project_evidence import checked_receipt, digest, job_setup, load, original_jars, pinned_runtime, within

ROLES = ("compile", "upstream-test", "observation", "checker")


def exact_task_jdk(requirement, build_id, entries, held):
    """Resolve a launcher among the installed JDK trees of this task, preferring the build's JDK."""
    if requirement.get("match") not in ("exact", "compatible"):
        return None
    candidates = []
    for jdk in entries:
        ident = jdk.get("id")
        if jdk.get("kind") != "jdk" or not ident or ident not in held or requirement.get("jdkId", ident) != ident:
            continue
        release = jdk.get("release") or {}
        tree = (jdk.get("tree") or {}).get("sha256")
        if (tree and job_setup.matches_release(release.get("JAVA_RUNTIME_VERSION") or release.get("JAVA_VERSION"), requirement.get("version"), requirement["match"])
                and requirement.get("vendor", release.get("IMPLEMENTOR")) == release.get("IMPLEMENTOR")
                and requirement.get("treeSha256", tree) == tree):
            candidates.append(ident)
    if build_id in candidates:
        return build_id
    if len(candidates) > 1:
        raise project_pr.Problem(f"{requirement.get('task', 'launcher')}: multiple pinned JDKs match {requirement['version']}: "
                                 f"{', '.join(sorted(candidates))}. Select a jdkId or treeSha256.")
    return next(iter(candidates), None)


def qualify(root, pair, plan, handoff, *, runtime=None, worker=False):
    requirements = plan.get("environments", {})
    if not isinstance(requirements, dict) or set(requirements) - set(ROLES):
        raise project_pr.Problem("register compile, upstream-test, observation and checker environments separately")
    answers = {}
    for role, required in requirements.items():
        if not isinstance(required, dict):
            raise project_pr.Problem(f"{role}: environment declaration must be an object")
        prepared = handoff.get("roleHandoffs", {}).get(role, handoff)
        if prepared["revisions"] != {"parent":pair["before"],"fix":pair["after"]}:
            raise project_pr.Problem(f"{role}: the task belongs to a different original deployment")
        if required.get("setup") and required["setup"] != prepared.get("setup"):
            raise project_pr.Problem(f"{role}: the selected readiness source differs")
        selected = (prepared.get("buildJdk") if role in ("compile", "upstream-test") else None) or prepared.get("jdk")
        if not isinstance(selected, dict) or not selected.get("id") or not selected.get("treeSha256"):
            raise project_pr.Problem(f"{role}: setup must name the selected JDK and its tree digest")
        path = within(root, prepared["lock"])
        if digest(path.read_bytes()) != prepared["lockSha256"]:
            raise project_pr.Problem("the input lock changed after setup")
        lock = load(path)
        jdk = next((x for x in lock.get("entries", []) if x.get("id") == selected["id"] and x.get("kind") == "jdk"), {})
        if jdk.get("tree", {}).get("sha256") != selected["treeSha256"] or jdk.get("path") != selected.get("path"):
            raise project_pr.Problem(f"{role}: the selected JDK differs from its pinned tree")
        release = jdk.get("release") or {}
        actual = release.get("JAVA_RUNTIME_VERSION") or release.get("JAVA_VERSION")
        if not actual:
            raise project_pr.Problem(f"{role}: the input lock lacks release information for {selected['id']}")
        mode, wanted = required.get("match"), required.get("version")
        if mode not in ("exact", "compatible") or not isinstance(wanted, str) or not wanted:
            raise project_pr.Problem(f"{role}: declare an exact build or compatible feature release")
        ok = job_setup.matches_release(actual, wanted, mode)
        if not ok or required.get("vendor", release.get("IMPLEMENTOR")) != release.get("IMPLEMENTOR"):
            raise project_pr.Problem(f"{role}: needs {wanted} ({mode}), prepared {actual} from {release.get('IMPLEMENTOR')}")
        if required.get("treeSha256", selected["treeSha256"]) != selected["treeSha256"]:
            raise project_pr.Problem(f"{role}: the prepared JDK tree digest differs")
        if not isinstance(required.get("task"), str) or not required["task"]:
            raise project_pr.Problem(f"{role}: declare the setup task for this environment")
        task, mapping = served(root, plan, prepared, role, required["task"], revised_names(root, pair), worker=worker)
        if required.get("jdkId") and (selected["id"] != required["jdkId"] or
                                      selected["id"] not in task.get("lockedTools", [])):
            raise project_pr.Problem(f"{role}: the readiness task did not include the selected toolchain")
        if "buildJdk" in prepared and role in ("observation", "checker"):
            path = within(root, task["receipt"])
            receipt = checked_receipt(load(path), task, worker=worker) if path.is_file() else {}
            if (receipt.get("key") != task["receiptKey"] or selected["id"] not in receipt.get("lock", {}).get("entries", [])
                    or not any(r.get("verified") is True and r.get("path") == jdk["path"] and r.get("sha256") == selected["treeSha256"]
                               for r in receipt.get("reads", []) if isinstance(r, dict))):
                raise project_pr.Problem(f"{role}: the task receipt did not verify the selected JDK tree")
        if artifacts := required.get("artifacts"):
            originals = original_jars(prepared, task)
            if set(artifacts) != {"parent", "fix"}:
                raise project_pr.Problem(f"{role}: identify the original artifact on both revisions")
            for side, expected in artifacts.items():
                available = {j["name"]:j["sha256"] for j in originals[side]}
                if not expected or any(available.get(name) != sha for name,sha in expected.items()):
                    raise project_pr.Problem(f"{role}: the {side} artifact or flavor differs from the registered bytes")
                if runtime is not None and role in ("observation", "checker"):
                    for launch, deployment in runtime["deployments"].items():
                        order = deployment["classpath"][side]
                        for name, sha in expected.items():
                            entries = [runtime["sha256"].get(p) for p in order if Path(p).name == name]
                            if not entries or any(value != sha for value in entries):
                                raise project_pr.Problem(f"{role}: {launch} {side} classpath needs the registered {name} artifact")
        answers[role] = {"requested": required, "resolved": {"version": actual, "vendor": release.get("IMPLEMENTOR"),
                         "treeSha256": selected["treeSha256"]}, "receiptKey": task["receiptKey"],
                         "jobReceiptSha256": task["jobReceiptSha256"], "revisions": handoff["revisions"],
                         # The plan's task under another name: which task served it, by the setup's recorded mapping.
                         **({"servedBy": {"planTask": required["task"], "task": task["task"], "by": mapping.get("by"), "why": mapping.get("why")}}
                            if mapping else {})}
    return answers


def revised_names(root, pair):
    """The task names a recorded revision gave this comparison's plan (project_plan.py): none for a plan as frozen."""
    try:
        return job_setup.revision_named(root / project_pr.folder(pair))
    except (project_pr.Problem, KeyError, TypeError):
        return frozenset()


def served(root, plan, prepared, role, name, held=frozenset(), *, worker=False):
    """The prepared task that serves the task a plan's role names, and the mapping it is served by (None for a task
    of the plan's own name). A setup may serve the plan's task under another name only by a mapping it recorded
    (`jobs/setup.py map`, the handoff's `serves`), and only where the mapped task's own receipt meets what the role
    needs (`setup.falls_short`: its level, its inventories, a caller's runtime closure): the receipt is read, never
    the setup's word. Until 2026-12-04 the lookup was by the exact name alone, and three setups that had served
    `caller-runtime` as `landed-tests` were refused with no word of either name (VF-108)."""
    passed = {t["task"]: t for t in prepared["tasks"] if t["jobStatus"] == "passed" and t["receiptKey"] and t["jobReceiptSha256"]}

    def short_of(task, whole=True):
        path = within(root, task["receipt"]) if task.get("receipt") else None
        needs = job_setup.role_needs(plan, role)
        receipt = checked_receipt(load(path), task, worker=worker) if path and path.is_file() else None
        return job_setup.falls_short(receipt, task["receiptKey"], needs if whole else {**needs, "runtime": False})
    if name in passed:
        # Under the plan's own name the task is held to the role by its receipt: its level, the tests it ran, what
        # it built. A name a revision gave the plan (the setup revised the plan to name the task it prepared) and
        # the copy `setup.py expand` writes under the plan's name (`fromPlan`) are held as a mapped task is, the
        # runtime closure included (setup.role_needs). A receipt that is not in this checkout is not read against
        # the role (a task of the plan's own name was never refused for that), except for a revised name.
        path = within(root, passed[name]["receipt"]) if passed[name].get("receipt") else None
        whole = name in held or bool(passed[name].get("fromPlan"))
        if (name in held or "workerReceipt" in passed[name] or (path and path.is_file())) and (short := short_of(passed[name], whole)):
            raise project_pr.Problem(f"{role}: the plan was revised to name the task `{name}`, which does not meet the role: {short}" if name in held else
                                     f"{role}: the task `{name}` does not meet the role: {short}")
        return passed[name], None
    have = ", ".join(f"`{t['task']}`" + (f" at `{t['level']}`" if t.get("level") else "") for t in prepared["tasks"]) or "none"
    mapping = next((m for m in prepared.get("serves") or [] if m.get("planTask") == name), None)
    if not mapping:
        raise project_pr.Problem(f"{role}: the requested task has no passed readiness receipt: the plan names `{name}`, and the setup has no passed task of "
                                 f"that name and records no mapping for it (its tasks: {have}). Add the task, map it to one that meets the role "
                                 f"(`jobs/setup.py map`), or revise the plan to name the task that was prepared (`project_plan.py revise`)")
    # A mapping is the record `setup.py map` kept beside the setup's request, which the handoff's entry names: one
    # written into a handoff by hand has none, and is no mapping.
    request = (prepared.get("setup") or {}).get("request")
    unrecorded = job_setup.mapping_unrecorded(within(root, request).parent, (prepared.get("setup") or {}).get("case"), mapping) if request else \
        "the handoff names no setup request to read the mapping's record beside"
    if unrecorded:
        raise project_pr.Problem(f"{role}: {unrecorded}")
    task = passed.get(mapping.get("task"))
    if not task:
        raise project_pr.Problem(f"{role}: the plan's task `{name}` is mapped to `{mapping.get('task')}`, which has no passed readiness receipt (the setup's tasks: {have})")
    short = short_of(task)
    if short:
        raise project_pr.Problem(f"{role}: the plan's task `{name}` is mapped to `{task['task']}`, which does not meet the role: {short}")
    return task, mapping


def with_control_stops(claims, blocked):
    """Propagate the first withheld prerequisite to each question that needs its control."""
    stops = dict(blocked)
    while dependent := [q for q in claims if q["id"] not in stops and q.get("control") in stops]:
        for q in dependent:
            stops[q["id"]] = "independent control is blocked: " + stops[q["control"]]
    return stops


def admission(root, pair, plan, handoff, *, worker=False):
    """Withhold dependent questions and their consumers while independent claims remain runnable."""
    runtime = pinned_runtime(root, plan)
    routing = project_routing.checked(root / project_pr.folder(pair), pair) if pair.get("routingSha256") else None
    subjects = {row["id"]: row for row in routing["rows"]} if routing else {}
    environments = plan.get("environments", {})
    prepared, stops = {}, {}
    if plan.get("callPath"):
        from project_call_path import first_blocker
        if reason := first_blocker(root, pair, plan):
            stops["callPath"] = reason
    for role, requirement in environments.items():
        try:
            prepared.update(qualify(root, pair, {"environments":{role:requirement}, "route":plan.get("route")}, handoff, runtime=runtime, worker=worker))
        except project_pr.Problem as exc:
            stops[role] = str(exc)
    route = plan.get("route", {})
    route_mapping = None
    if route.get("setupTask") and route.get("kind") in ("public-comparison", "numbered-target"):
        # The task the proof job runs on is looked up as a role's is: by its name, or by the setup's mapping, held to its receipt.
        try:
            task, route_mapping = served(root, plan, handoff, "route", route["setupTask"], revised_names(root, pair), worker=worker)
        except project_pr.Problem as exc:
            stops["route"] = str(exc)
    native = route.get("formalAttempt")
    if native and (native.get("claim") not in {q["id"] for q in plan["claims"]} or "checker" not in environments):
        raise project_pr.Problem("bind the strict attempt to a registered question and checker environment")
    blocked = {}
    for q in plan["claims"]:
        roles = q.get("requiresRoles", list(environments))
        if not isinstance(roles,list) or any(r not in environments for r in roles):
            raise project_pr.Problem(f"{q['id']}: register each required role before admission")
        if route.get("kind") in ("public-comparison", "numbered-target"):
            required = ["observation"]
            if route["kind"] == "numbered-target" or (native and q["id"] == native["claim"]):
                required.append("checker")
            if any(r not in environments for r in required):
                raise project_pr.Problem(f"{q['id']}: register the environments used by the executable route")
            roles = list(dict.fromkeys([*roles, *required]))
        scope = project_routing.behavioral_stop(routing, subjects.get(q.get("subjectId"))) if routing else None
        why = scope or next((stops[r] for r in roles if r in stops), None) or stops.get("route") or stops.get("callPath")
        if why:
            blocked[q["id"]] = why
    blocked = with_control_stops(plan["claims"], blocked)
    allowed = [q["id"] for q in plan["claims"] if q["id"] not in blocked]
    return {"eligible":allowed,"blocked":blocked,"prepared":prepared,"roleStops":stops,
            # The route's task under another name: which task the proof job runs on, by the setup's recorded mapping.
            **({"routeServedBy": {"planTask": route["setupTask"], "task": task["task"], "by": route_mapping.get("by"), "why": route_mapping.get("why")}}
               if route_mapping else {})}


def execution_admission(root, pair, plan, handoff, execution):
    """Reopen the gate for every routed attempt, including numbered targets without a JVM observations file."""
    gate = admission(root, pair, plan, handoff)
    recorded = execution.get("roleAdmission")
    # Early routed workers did not write the gate when running the entire registration.
    if (recorded is not None or gate["blocked"]) and recorded != gate:
        raise project_pr.Problem("the admitted questions differ from their registered environment requirements")
    withheld = {(ident, side) for ident in gate["blocked"] for side in ("parent", "fix")}
    for row in execution["rows"]:
        ident, side = row["claim"], row["side"]
        if side not in ("parent", "fix") or (ident not in gate["eligible"] and ident not in gate["blocked"]):
            raise project_pr.Problem("the execution contains an unregistered question or revision side")
        if ident in gate["blocked"]:
            if (row["kind"] != "open" or row.get("receipt") or (ident, side) not in withheld
                    or row.get("blocker") != gate["blocked"][ident]):
                raise project_pr.Problem("an environment-blocked question must keep its admission reason on each side")
            withheld.remove((ident, side))
    if withheld:
        raise project_pr.Problem("the execution omits an environment-blocked question or revision side")
    return gate


def runtime_setup(root, pair, primary, requirement):
    """Nominate an exact existing observation setup; the ordinary setup handoff authenticates it."""
    if requirement.get("match") != "exact":
        return None
    primary_record = within(root, primary["request"]).with_name("setup-record.json")
    for record in sorted((root/"verification/setups").glob("*/setup-record.json"), key=lambda p: (p != primary_record, p)):
        request_file = record.with_name("request.json")
        lock_file = record.with_name("input-lock.json")
        if not request_file.is_file() or not lock_file.is_file():
            continue
        setup = load(request_file)
        candidates = [c for c in setup["cases"] if c["case"] == primary["case"] and
                      c.get("revisions") == {"parent":pair["before"],"fix":pair["after"]} and
                      c.get("pullRequest","").lower() == pair["url"]]
        if not candidates:
            continue
        candidate = candidates[0]
        ready = {t["task"]: t for t in load(record).get("ready", []) if t["case"] == candidate["case"]}
        name = requirement["task"]
        if name not in ready:
            name = next((m["task"] for m in candidate.get("serves", []) if m["planTask"] == name), name)
        if name not in ready:
            continue
        build_id = "tool:" + candidate.get("jdk", "")
        if exact_task_jdk(requirement, build_id, load(lock_file)["entries"], ready[name].get("lock", [build_id])):
            if str(request_file.relative_to(root)) == primary["request"]:
                return primary
            return {"request":str(request_file.relative_to(root)),"record":str(record.relative_to(root)),
                    "case":candidate["case"],"created":False}
    return None
