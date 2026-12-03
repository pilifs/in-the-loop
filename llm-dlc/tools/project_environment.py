"""Check the prepared environment for each registered role before admitting an executable claim."""
from pathlib import Path

import project_pr
import project_routing
from project_evidence import digest, load, original_jars, pinned_runtime, within

ROLES = ("compile", "upstream-test", "observation", "checker")


def qualify(root, pair, plan, handoff, *, runtime=None):
    requirements = plan.get("environments", {})
    if not isinstance(requirements, dict) or set(requirements) - set(ROLES):
        raise project_pr.Problem("register compile, upstream-test, observation and checker environments separately")
    answers = {}
    for role, required in requirements.items():
        prepared = handoff.get("roleHandoffs", {}).get(role, handoff)
        if prepared["revisions"] != {"parent":pair["before"],"fix":pair["after"]}:
            raise project_pr.Problem(f"{role}: the task belongs to a different original deployment")
        if required.get("setup") and required["setup"] != prepared.get("setup"):
            raise project_pr.Problem(f"{role}: the selected readiness source differs")
        selected = prepared["jdk"]
        path = within(root, prepared["lock"])
        if digest(path.read_bytes()) != prepared["lockSha256"]:
            raise project_pr.Problem("the input lock changed after setup")
        lock = load(path)
        jdk = next((x for x in lock["entries"] if x["id"] == selected["id"] and x["kind"] == "jdk"), {})
        if jdk.get("tree", {}).get("sha256") != selected["treeSha256"]:
            raise project_pr.Problem(f"{role}: the selected JDK differs from its pinned tree")
        release = jdk["release"]
        actual = release.get("JAVA_RUNTIME_VERSION", release["JAVA_VERSION"])
        mode, wanted = required["match"], required["version"]
        if mode not in ("exact", "compatible") or not isinstance(wanted, str) or not wanted:
            raise project_pr.Problem(f"{role}: declare an exact build or compatible feature release")
        feature = actual.removeprefix("1.").split(".")[0].split("+")[0].split("-")[0]
        ok = actual == wanted if mode == "exact" else feature == wanted
        if not ok or required.get("vendor", release.get("IMPLEMENTOR")) != release.get("IMPLEMENTOR"):
            raise project_pr.Problem(f"{role}: needs {wanted} ({mode}), prepared {actual} from {release.get('IMPLEMENTOR')}")
        if required.get("treeSha256", selected["treeSha256"]) != selected["treeSha256"]:
            raise project_pr.Problem(f"{role}: the prepared JDK tree digest differs")
        task = next((t for t in prepared["tasks"] if t["task"] == required["task"] and t["jobStatus"] == "passed"), None)
        if not task or not task["receiptKey"] or not task["jobReceiptSha256"]:
            raise project_pr.Problem(f"{role}: the requested task has no passed readiness receipt")
        if required.get("jdkId") and (selected["id"] != required["jdkId"] or
                                      selected["id"] not in task.get("lockedTools", [])):
            raise project_pr.Problem(f"{role}: the readiness task did not include the selected toolchain")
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
                         "jobReceiptSha256": task["jobReceiptSha256"], "revisions": handoff["revisions"]}
    return answers


def with_control_stops(claims, blocked):
    """Propagate the first withheld prerequisite to each question that needs its control."""
    stops = dict(blocked)
    while dependent := [q for q in claims if q["id"] not in stops and q.get("control") in stops]:
        for q in dependent:
            stops[q["id"]] = "independent control is blocked: " + stops[q["control"]]
    return stops


def admission(root, pair, plan, handoff):
    """Withhold dependent questions and their consumers while independent claims remain runnable."""
    runtime = pinned_runtime(root, plan)
    routing = project_routing.checked(root / project_pr.folder(pair), pair) if pair.get("routingSha256") else None
    subjects = {row["id"]: row for row in routing["rows"]} if routing else {}
    environments = plan.get("environments", {})
    prepared, stops = {}, {}
    for role, requirement in environments.items():
        try:
            prepared.update(qualify(root, pair, {"environments":{role:requirement}}, handoff, runtime=runtime))
        except project_pr.Problem as exc:
            stops[role] = str(exc)
    route = plan.get("route", {})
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
        why = scope or next((stops[r] for r in roles if r in stops), None)
        if why:
            blocked[q["id"]] = why
    blocked = with_control_stops(plan["claims"], blocked)
    allowed = [q["id"] for q in plan["claims"] if q["id"] not in blocked]
    return {"eligible":allowed,"blocked":blocked,"prepared":prepared,"roleStops":stops}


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
    for record in sorted((root/"verification/setups").glob("*/setup-record.json")):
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
        task = next((t for t in load(record).get("ready", []) if
                     t["case"] == candidate["case"] and t["task"] == requirement["task"]), None)
        selected_id = requirement.get("jdkId") or "tool:" + candidate.get("jdk", "")
        if not task or requirement.get("jdkId") and selected_id not in task.get("lock", []):
            continue
        selected = next((t for t in load(lock_file)["entries"] if t["id"] == selected_id and t["kind"] == "jdk"), {})
        release = selected.get("release", {})
        if (release.get("JAVA_RUNTIME_VERSION") == requirement["version"] and
                requirement.get("vendor",release.get("IMPLEMENTOR")) == release.get("IMPLEMENTOR") and
                requirement.get("treeSha256",selected.get("tree",{}).get("sha256")) == selected.get("tree",{}).get("sha256")):
            if str(request_file.relative_to(root)) == primary["request"]:
                return primary
            return {"request":str(request_file.relative_to(root)),"record":str(record.relative_to(root)),
                    "case":candidate["case"],"created":False}
    return None
