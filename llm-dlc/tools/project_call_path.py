"""Check the same caller, ordered original deployment and required setup roles at admission and review."""
import json
from pathlib import Path
import re

from project_evidence import JobOutput, digest, job_setup, load, within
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
        registration = load(path)
        expected = preflight(root, registration, pair)
        if plan.get("route",{}).get("kind") in ("public-comparison","numbered-target"):
            actor = within(root,registration["task"]["path"])
            if digest(actor.read_bytes()) != registration["task"]["sha256"]:
                return "observation: the original launch task changed"
            source = load(actor).get("sourceSha256")
            candidate = within(root,plan["route"]["asset"])/"caller"
            if source not in {digest(p.read_bytes()) for p in candidate.rglob("*") if p.suffix in (".java",".kt") and p.is_file()}:
                return f"observation: the executable route uses a different caller than {registration['class']}"
            if plan["route"]["kind"] == "public-comparison":
                from project_evidence import pinned_runtime
                runtime = pinned_runtime(root,plan) or {}
                selected_runtime = runtime.get("deployments",{}).get(ref.get("deployment","pins"),{})
                for side,order in registration["deployments"].items():
                    paths = selected_runtime.get("classpath",{}).get(side)
                    if not isinstance(paths,list) or [(Path(p).name,runtime["sha256"].get(p)) for p in paths] != [
                            (r["file"],r["sha256"]) for r in order]:
                        return f"observation {side}: the queued deployment differs from the cheap launch"
            selected = ref.get("receipt")
            if not selected:
                return f"observation: obtain the cheap launch receipt for {registration['class']} on both original deployments"
            read = JobOutput(root,selected["job"],selected.get("location"))
            if digest(read.raw) != selected["sha256"] or read.receipt["status"] != "passed" or read.receipt.get("fulfillment",{}).get("state") != "fulfilled":
                return "observation: the registered launch collector differs or did not fulfill its outputs"
            result = json.loads(read.output(selected["output"]))
            if (result.get("registrationSha256") != ref["sha256"] or result.get("admission") != expected
                    or result.get("job") != selected["job"] or set(result.get("sides",{})) != {"parent","fix"}):
                return "observation: the launch used another caller registration, deployment or revision"
            for side, data in result["sides"].items():
                if (data.get("callerClasses") != registration["callerClasses"] or data.get("deployment") != registration["deployments"][side]
                        or data.get("revision") != expected["revisions"][side]):
                    return f"observation {side}: the launch used different caller bytes or artifact order"
                wanted = {c:r["sha256"] for c,r in registration["providers"][side].items()}
                cls = registration["class"]
                wanted[cls] = registration["callerClasses"][cls.replace(".","/")+".class"]
                for name, sha in wanted.items():
                    if data.get("bindings",{}).get(name,{}).get("sha256") != sha:
                        return f"observation {side}: the launch did not bind the prepared class {name}"
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return str(exc)
    return None
