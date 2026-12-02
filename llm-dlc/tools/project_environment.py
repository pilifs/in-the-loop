"""Check the prepared environment for each registered role before admitting an executable claim."""
from pathlib import Path

import project_pr
from project_evidence import digest, load, original_jars, within

ROLES = ("compile", "upstream-test", "observation", "checker")


def qualify(root, pair, plan, handoff):
    requirements = plan.get("environments", {})
    if not isinstance(requirements, dict) or set(requirements) - set(ROLES):
        raise project_pr.Problem("register compile, upstream-test, observation and checker environments separately")
    answers = {}
    for role, required in requirements.items():
        selected = handoff["jdk"]
        path = within(root, handoff["lock"])
        if digest(path.read_bytes()) != handoff["lockSha256"]:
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
        ok = actual == wanted if mode == "exact" else actual.split(".")[0].split("+")[0] == wanted
        if not ok or required.get("vendor", release.get("IMPLEMENTOR")) != release.get("IMPLEMENTOR"):
            raise project_pr.Problem(f"{role}: needs {wanted} ({mode}), prepared {actual} from {release.get('IMPLEMENTOR')}")
        if required.get("treeSha256", selected["treeSha256"]) != selected["treeSha256"]:
            raise project_pr.Problem(f"{role}: the prepared JDK tree digest differs")
        task = next((t for t in handoff["tasks"] if t["task"] == required["task"] and t["jobStatus"] == "passed"), None)
        if not task or not task["receiptKey"] or not task["jobReceiptSha256"]:
            raise project_pr.Problem(f"{role}: the requested task has no passed readiness receipt")
        if artifacts := required.get("artifacts"):
            originals = original_jars(handoff, task)
            if set(artifacts) != {"parent", "fix"}:
                raise project_pr.Problem(f"{role}: identify the original artifact on both revisions")
            for side, expected in artifacts.items():
                available = {j["name"]:j["sha256"] for j in originals[side]}
                if not expected or any(available.get(name) != sha for name,sha in expected.items()):
                    raise project_pr.Problem(f"{role}: the {side} artifact or flavor differs from the registered bytes")
        answers[role] = {"requested": required, "resolved": {"version": actual, "vendor": release.get("IMPLEMENTOR"),
                         "treeSha256": selected["treeSha256"]}, "receiptKey": task["receiptKey"],
                         "jobReceiptSha256": task["jobReceiptSha256"], "revisions": handoff["revisions"]}
    return answers
