"""Check the same caller, ordered original deployment and required setup roles at admission and review."""
from pathlib import Path
import re

from project_evidence import digest, job_setup, load, within
from project_pr import Problem


def preflight(root, request, pair):
    pins = {"parent":pair["before"], "fix":pair["after"]}
    if request.get("revisions") != pins or not request.get("roles"):
        raise Problem("register the caller's original revisions and required setup roles")
    for role, selector in request["roles"].items():
        path = within(root, selector["receipt"])
        if not path.is_file():
            raise Problem(f"{role}: missing readiness receipt {selector['receipt']}")
        receipt = load(path)
        level = receipt.get("level")
        if level not in job_setup.readiness.LEVELS or job_setup.readiness.LEVELS.index(level) < job_setup.readiness.LEVELS.index(selector["level"]):
            raise Problem(f"{role}: needs {selector['level']}, prepared {level}")
        if reason := job_setup.shows_ready(receipt, selector["key"], level):
            raise Problem(f"{role}: {reason}")
        identity = receipt["operation"]["describes"]
        if (identity.get("revisions") != pins or identity.get("task") != selector["task"]
                or digest(path.read_bytes()) != selector["sha256"]):
            raise Problem(f"{role}: the prepared task or side differs from {selector['task']}")
    lock = within(root, request["lock"]["path"])
    if digest(lock.read_bytes()) != request["lock"]["sha256"]:
        raise Problem("the prepared input lock changed")
    if not any(e.get("kind") == "jdk" and e.get("tree",{}).get("sha256") == request["jdk"]["lockTree"]
               for e in load(lock)["entries"]):
        raise Problem("observation: the caller's JDK is absent from its input lock")
    for side in pins:
        archives = request["deployments"].get(side, [])
        if not archives:
            raise Problem(f"observation {side}: missing ordered original artifacts")
        for cls, binding in request["providers"][side].items():
            index = binding["index"]
            if (type(index) is not int or not 0 <= index < len(archives) or archives[index]["sha256"] != binding["archive"]
                    or not re.fullmatch("[a-f0-9]{64}", binding.get("sha256",""))):
                raise Problem(f"observation {side}: missing registered artifact or class {cls}")
        if not request["providers"][side] or not request.get("callerClasses"):
            raise Problem(f"observation {side}: missing caller or claim-relevant provider")
    return {"admitted":True, "roles":{k:v["key"] for k,v in request["roles"].items()},
            "jdk":request["jdk"], "revisions":pins}


def first_blocker(root, pair, plan):
    ref = plan.get("callPath")
    if not ref:
        return None
    try:
        path = within(root, ref["path"])
        if digest(path.read_bytes()) != ref["sha256"]:
            return "observation: the registered caller path changed"
        preflight(root, load(path), pair)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return str(exc)
    return None
