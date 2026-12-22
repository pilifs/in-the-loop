"""Join a pinned project comparison to setup and to the original outputs the runner recorded."""
from __future__ import annotations

import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import zlib

import project_pr
import project_routing

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "jobs"))
import setup as job_setup
import project_inputs


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load(path):
    return json.loads(Path(path).read_bytes())


def exhausted_unwinding(verdict):
    """The loops whose unwinding ran out in a run of the strict checker, as its own numbers name them
    (`search.native.exhausted_unwinding`: class, method, pc, line, the bound, and where the checker reads a constant
    trip count, `trips` and the `covering_unwind`), and the least `--unwind` that covers them all: None when none ran
    out, or one of them has no constant trip count. An exhausted unwinding is the first stop of such a run: past it
    the checker goes on from an invariant, and a gap it then meets may be one no run reaches (Commons Codec #455)."""
    native = ((verdict or {}).get("search") or {}).get("native") or {}
    rows = [r for r in native.get("exhausted_unwinding") or [] if isinstance(r, dict) and isinstance(r.get("class"), str)]
    covering = [r.get("covering_unwind") for r in rows]
    offered = max(covering) if rows and all(type(n) is int and n > 0 for n in covering) else None
    return rows, offered


def within(directory, name):
    from review_preparation import registered_read
    path = directory / name
    if not job_setup.inside(str(name)) or not (path.resolve().is_relative_to(directory.resolve()) or registered_read(directory, path)):
        raise project_pr.Problem(f"evidence path leaves its registered directory: {name}")
    return path


def write(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def registered_plan(directory, pair):
    """The plan in force for a comparison: `plan.json`, checked. Where the plan was revised by a later phase
    (project_plan.py), `plan.json` is the latest revision and must be the plan that revision left: the frozen plan
    and every revision before it are kept beside it."""
    plan = load(directory / "plan.json")
    if (directory / "plan-revisions").is_dir():
        import project_plan
        project_plan.in_force(directory)
    return validated(plan, directory, pair)


def check_readback_pins(root, plan):
    """Before spending on a job, require each registered history's class pins on the claim that will be graded."""
    route = plan.get("route") or {}
    if route.get("kind") != "public-comparison" or not route.get("asset"):
        return
    manifest = within(root, route["asset"]) / "comparison.json"
    if manifest.is_file():
        claims = {c["id"]: c for c in plan["claims"]}
        missing = [q["id"] for q in load(manifest)["questions"] if q["id"] in claims and
                   "preparedClasses" in q and "preparedClasses" not in claims[q["id"]]]
        if missing:
            raise project_pr.Problem(f"{', '.join(missing)}: copy the public readback's preparedClasses into the registered claim")


def retained_source(pair, selection):
    """The sibling assessment that owns an explicitly selected historical job."""
    if not isinstance(selection, dict) or not isinstance(selection.get("assessment"), str):
        raise project_pr.Problem("a retained attempt must name its original assessment")
    prior = project_pr.folder({**pair, "assessment": selection["assessment"]})
    if not pair.get("assessment") or prior == project_pr.folder(pair):
        raise project_pr.Problem("a retained attempt needs two distinct assessments of the same comparison")
    return prior


def retained_registration(root, pair, plan):
    selection = plan["retainedAttempt"]
    prior = retained_source(pair, selection)
    number = selection["revision"]
    if type(number) is not int or number < 1 or (
        selection["plan"] != str(prior / "plan-revisions" / f"{number}.plan.json")
        or selection["comparison"] != str(prior / "comparison.json")
    ):
        raise project_pr.Problem("name the historical assessment's exact comparison and numbered plan")
    registration = within(root, selection["plan"]).read_bytes()
    original = json.loads(registration)
    owner = load(within(root, selection["comparison"]))
    if (project_pr.folder(owner) != prior or owner["kind"] != pair["kind"]
            or original.get("assessment") != owner["assessment"]
            or original.get("route", {}).get("kind") != "public-comparison"
            or digest(registration) != selection["planSha256"]):
        raise project_pr.Problem("the original registration differs from the selected public comparison")
    # Permit the successor to describe its delivery. Every evidence-bearing field, including the
    # routing, schedule, claim predictions, independent controls and roles, stays bound to the job.
    labels = {"assessment", "entry", "brief", "summary", "priorWork", "retainedAttempt"}
    if {k: v for k, v in original.items() if k not in labels} != {k: v for k, v in plan.items() if k not in labels}:
        raise project_pr.Problem("the successor changed the original registered evidence or claim scope")
    if not re.fullmatch(r"\d{8}-\d{6}-[A-Za-z0-9._-]+", str(selection.get("job", ""))) or not re.fullmatch(
            r"[0-9a-f]{64}", str(selection.get("receiptSha256", ""))):
        raise project_pr.Problem("a retained attempt needs one exact job and receipt digest")
    return prior, owner["entry"]


def validated(plan, directory, pair):
    """PLAN checked as the registered plan of this comparison is: a plan on file, or a successor before it is recorded."""
    if (plan.get("schema") != "project-review-plan/v1" or plan.get("url") != pair["url"] or
            plan.get("revisions") != {"parent": pair["before"], "fix": pair["after"]}):
        raise project_pr.Problem("the registered plan does not identify the submitted PR and exact comparison")
    routing = project_routing.checked(directory, pair)
    if routing:
        if plan.get("routingSha256") != pair["routingSha256"] or plan.get("assessment") != pair.get("assessment"):
            raise project_pr.Problem("register the plan against this exact routing decision and assessment")
        if plan.get("route", {}).get("kind") == "pinned-source":
            if ({k:v for k,v in plan.items() if k != "reuse"} != project_routing.source_plan(pair, routing)
                    or routing["decision"] != "scope"):
                raise project_pr.Problem("zero behavioral claims require the registered source-only disposition")
            return plan
        if routing["decision"] == "scope":
            raise project_pr.Problem("a behavioral audit requires a separate assessment")
    rows = plan.get("claims")
    if (not isinstance(rows, list) or not rows or
            any(not isinstance(r, dict) or not all(isinstance(r.get(k), str) and r[k].strip()
                for k in ("id", "statement", "role", "basis", "domain")) for r in rows) or
            len({r["id"] for r in rows}) != len(rows)):
        raise project_pr.Problem("register each material claim once with a statement, role, domain and independent basis")
    for row in rows:
        if "observerChallenge" in row:
            challenge = row["observerChallenge"]
            if not isinstance(challenge,dict) or any(not isinstance(challenge.get(key),str) or not challenge[key].strip()
                    for key in ("alternative","observation","independentControl")):
                raise project_pr.Problem(f"{row['id']}: register the plausible alternative, distinguishing readback and independent control")
    if plan.get("finiteDomains"):
        from project_selector_domain import validate
        validate(plan)
    if routing and not plan.get("reuse"):
        route = plan.get("route") or {}
        environments = plan.get("environments",{})
        if route.get("kind") in ("public-comparison","numbered-target") and "observation" not in environments:
            raise project_pr.Problem("register the original observation environment before admitting this executable plan")
        if (route.get("kind") == "numbered-target" or route.get("formalAttempt")) and "checker" not in environments:
            raise project_pr.Problem("register the checker semantics environment for the strict claim")
        subjects = {r["id"] for r in routing["rows"]}
        controls = {r["id"] for r in rows if r["role"].lower() in ("control", "preservation")}
        for row in rows:
            if row.get("subjectId") not in subjects or not row.get("falsifier"):
                raise project_pr.Problem(f"{row['id']}: name a routed changed subject and its falsifier")
        invalid = [f"{r['id']} -> {r.get('control')!r}" for r in rows if r.get("control") not in controls]
        if invalid:
            raise project_pr.Problem("each independent control must name a Control or Preservation claim. "
                                     f"Invalid references: {', '.join(invalid)}. Registered controls: "
                                     + (", ".join(sorted(controls)) or "none"))
    if any("preparedClasses" in r or "callProviders" in r for r in rows) and (plan.get("route") or {}).get("kind") == "public-comparison":
        base = directory.parents[len(project_pr.folder(pair).parts)-1]
        cases = load(within(base,plan["route"]["asset"])/"comparison.json")["questions"]
        for key in ("preparedClasses","callProviders"):
            if {r["id"]:r[key] for r in rows if key in r} != {r["id"]:r[key] for r in cases if key in r}:
                raise project_pr.Problem(f"the plan and public caller disagree on {key}")
    return plan


def compare_members(before, after):
    """Preserve an unknown baseline for historical setup receipts."""
    if before is None:
        return None
    return {name: {"setupSha256": before.get(name), "executedSha256": after.get(name)}
            for name in sorted(before.keys() | after.keys()) if before.get(name) != after.get(name)}


def describe_members(changes):
    if changes is None:
        return "Setup member inventory unavailable; member differences are unknown."
    if not changes:
        return "Identical member names and contents despite different archive hashes."
    labels = []
    for name, pair in changes.items():
        status = "added" if pair["setupSha256"] is None else "removed" if pair["executedSha256"] is None else "changed"
        labels.append(f"{status} {name}")
    return ", ".join(labels)


def route_task(plan, handoff):
    """The prepared task a plan's route runs on: the task of the name the plan gives (`route.setupTask`), or the one
    the setup mapped that name to (the handoff's `serves`, from `jobs/setup.py map`). None when the handoff has
    neither. Whether a mapped task meets the role is the gate's to say (project_environment.served)."""
    name = (plan.get("route") or {}).get("setupTask")
    tasks = {t["task"]: t for t in handoff.get("tasks") or []}
    if name in tasks:
        return tasks[name]
    mapping = next((m for m in handoff.get("serves") or [] if m.get("planTask") == name), None)
    return tasks.get(mapping.get("task")) if mapping else None


def staged_path(folder, row, declared=None):
    """Where a setup's build left one archive of a side, under that side's folder (`$CASE_JARS_TO/SIDE/`), found
    through what the setup recorded and not by a fixed layout. In order: the place the inventory's own row gives
    (`staged`); the place the setup record gives for the task (`staged`: a folder, or each archive's path by its
    name; `jobs/setup.py staged`); the side's folder itself, where the task template puts every archive. A record
    that names no place, with no file at the top, is read by the archive's name: the one file of that name below
    the folder. Two files of one name are not chosen between. Until 2026-12-04 the worker read the top of the
    folder alone, and two review jobs whose setups staged under `main/` stopped at their first digest check (VF-110)."""
    folder, name = Path(folder), row["name"]
    said = row.get("staged") or (declared.get(name) if isinstance(declared, dict) else f"{declared}/{name}" if declared else None)
    if said:
        if not job_setup.inside(said):
            raise project_pr.Problem(f"the setup records a place for {name} that leaves its side's folder: {said}")
        return folder / said
    if (folder / name).is_file():
        return folder / name
    found = sorted(p for p in folder.rglob(name) if p.is_file())
    if len(found) > 1:
        raise project_pr.Problem(f"{name} is staged in {len(found)} places under {folder.name}/ ({', '.join(str(p.relative_to(folder)) for p in found[:4])}): "
                                 "the setup's record must say which (`jobs/setup.py staged`)")
    return found[0] if found else folder / name


def original_jars(handoff, task):
    sides = {}
    for output in task["outputs"]:
        doc = output["contents"]
        for side, entry in doc.get("sides", {}).items():
            if entry["revision"] != handoff["revisions"].get(side):
                raise project_pr.Problem("artifact inventory belongs to another revision")
            sides[side] = entry["classpath"]
        if "jars" in doc:
            side = doc["step"]
            if doc["revision"] != handoff["revisions"].get(side):
                raise project_pr.Problem("setup artifact manifest belongs to another revision")
            sides[side] = doc["jars"]
    if set(sides) != {"parent", "fix"} or not all(sides.values()):
        raise project_pr.Problem("request a setup task that records both original artifact inventories")
    return sides


def target_side(target, side, revision):
    choices = [name for name in target["preparation"]["capturedBuilds"]
               if target["history"]["revisions"].get(name, {}).get("commit") == revision]
    if side in choices:
        return side
    if len(choices) != 1:
        raise project_pr.Problem(f"recover the numbered target's unambiguous {side} original deployment")
    return choices[0]


def pinned_runtime(root, plan):
    """Read the exact public launch manifest named by this registration, if it pins one."""
    route = plan.get("route", {})
    if "runtimeSha256" not in route:
        return None
    if route.get("kind") != "public-comparison":
        raise project_pr.Problem("a pinned public runtime needs a public-comparison route")
    path = within(within(root, route["asset"]), "runtime.json")
    if not path.is_file():
        raise project_pr.Problem(f"missing registered public runtime at {path.relative_to(root)} "
                                 f"(runtimeSha256 {route['runtimeSha256']})")
    if digest(raw := path.read_bytes()) != route["runtimeSha256"]:
        raise project_pr.Problem(f"{path.relative_to(root)} differs from the registered runtimeSha256")
    runtime = json.loads(raw)
    if (not isinstance(runtime, dict) or not isinstance(runtime.get("sha256"), dict)
            or not isinstance(runtime.get("deployments"), dict) or not runtime["deployments"]):
        raise project_pr.Problem("the pinned public runtime must identify its deployments and artifact digests")
    return runtime


def worker_receipt(summary, full, *, extra=()):
    """Keep only the role checks and runtime inventory needed inside an isolated project job.

    The worker has the prepared files, but no access to the private readiness store. Its job
    key covers these facts in handoff.json. On the host we reproduce them from the original
    receipt and use the complete inventory for qualification, including provider checks.
    """
    outputs = []
    hashes = set()
    for item in full["offline"].get("outputs", []):
        if not item["path"].endswith(("artifacts-parent.json", "artifacts-fix.json", "deployment.json")):
            continue
        row = {k: item[k] for k in ("path", "runtime") if k in item}
        row["archives"] = [{k: a[k] for k in ("name", "sha256", "entries") if k in a}
                           for a in item.get("archives", [])]
        outputs.append(row)
        hashes.update(r.get("sha256") for scope in row.get("runtime", {}).values() for r in scope.get("entries", []))
    files = [{"path": r["path"], "sha256": r["sha256"]} for r in full["bundle"]["files"]
             if r["sha256"] in hashes or r["path"] in extra]
    return {"receiptDigest": summary["metadata"]["receiptDigest"], "key": full["key"],
            "state": full["state"], "level": full["level"], "rounds": [{"result": full["rounds"][-1]["result"]}],
            "offline": {"outputs": outputs, "evidence": {"executed": full["offline"].get("evidence", {}).get("executed", 0)}},
            "bundle": {"digest": full["bundle"]["digest"], "files": files},
            "lock": {"entries": full.get("lock", {}).get("entries", [])},
            "reads": [{k: r[k] for k in ("path", "sha256", "verified")} for r in full.get("reads", [])
                      if r.get("verified") and r.get("sha256") and r.get("path")]}


def checked_receipt(summary, task, *, worker=False):
    """A worker consumes the pinned subset. Host admission and publication verify it independently."""
    import classpath as scopes
    if not summary.get("metadata"):
        if "workerReceipt" in task:
            raise project_pr.Problem("the projected readiness receipt lost its metadata reference")
        return summary
    facts = task.get("workerReceipt") or {}
    if (facts.get("receiptDigest") != summary["metadata"]["receiptDigest"]
            or any(facts.get(k) != summary.get(k) for k in ("key", "state", "level"))
            or facts.get("bundle", {}).get("digest") != summary.get("bundle", {}).get("digest")):
        raise project_pr.Problem("refresh the project handoff for this readiness metadata")
    if worker:
        return facts
    try:
        full = scopes.expanded(summary)
    except scopes.Problem as exc:
        raise project_pr.Problem(str(exc)) from None
    paths = {f["path"] for f in facts["bundle"]["files"]}
    if worker_receipt(summary, full, extra=paths) != facts:
        raise project_pr.Problem("the worker inventory differs from the verified readiness receipt")
    return full


def task_receipt(root, task, *, worker=False):
    import classpath as scopes
    path = root / str(task.get("receipt"))
    try:
        receipt = scopes.receipt_at(str(path) if path.is_file() else task["receiptKey"], expand=False)
    except scopes.Problem as exc:
        raise project_pr.Problem(str(exc)) from None
    if receipt["key"] != task["receiptKey"]:
        raise project_pr.Problem("the runtime scope belongs to another readiness receipt")
    return checked_receipt(receipt, task, worker=worker)


def scoped_runtime(root, runtime, task, jars, result=None, *, dependencies=None, worker=False):
    """A caller's runtime whose deployments take their class path from the task's readiness receipt, written out.

    A deployment of `runtime.json` may say `"classpath": {"receipt": {"module": MODULE}}` (or `"modules": [...]`, each
    module's own jar and scope in turn: what one leaves to its host as `provided`, another brings) in place of a list of jars
    for each side: the class path is then the module's resolved runtime scope as the receipt of the task records it
    (jobs/classpath.py): its own jar, its sibling modules' jars at the same revision, and its dependencies in the
    build's order. Anything beside that scope is declared with its reason (`without`, `replace`, `extra`) and is
    recorded with the run. Six observations of Tika #3543 threw NoClassDefFoundError over a hand-written list that
    left out a jar the sealed bundle held, and Caffeine #2010's list lacked its sibling module (2026-12-02, -03).
    A jar the task built is named by the digest of the task's own inventory, as a hand-written list names it; the
    receipt's record of the same archive must be that build, by its bytes or its entries. The worker can
    request the dependency rows as well, since the bundle path and the launch filename can differ.
    `"scope": NAME` takes another scope the task kept in place of the runtime one, such as a Gradle module's
    `testRuntimeClasspath`: Spring Boot's modules have the context runner in their test scope alone, and that
    scope is one resolution by the build, where a runtime scope joined with a test module's is none
    (boot-u31-u35-actuator, 2026-12-22)."""
    asked = {name: d["classpath"]["receipt"] for name, d in ((runtime or {}).get("deployments") or {}).items()
             if isinstance(d.get("classpath"), dict) and "receipt" in d["classpath"]}
    if not asked:
        return runtime
    import archives
    import classpath as scopes
    runtime = json.loads(json.dumps(runtime))
    try:
        receipt = task_receipt(root, task, worker=worker)
        for name, spec in asked.items():
            document = scopes.written(receipt, spec.get("modules") or spec["module"], without=[tuple(x) for x in spec.get("without") or []],
                                      replace=[tuple(x) for x in spec.get("replace") or []], extra=[tuple(x) for x in spec.get("extra") or []],
                                      scope_name=spec.get("scope") or "runtime")
            for side, rows in document["sides"].items():
                products = {row["name"]: row for row in jars[side]}
                for row in rows:
                    if row["kind"] in ("own", "sibling"):
                        mine = products.get(Path(row["file"]).name)
                        if mine is None or archives.bound(row, mine) is None:
                            raise project_pr.Problem(f"the task's inventory of the {side} does not hold {row['file']} as its receipt records it")
                        expected = mine["sha256"]
                    else:
                        expected = row["sha256"]
                        if dependencies is not None:
                            dependencies[name, side, row["file"]] = row
                    if runtime["sha256"].setdefault(row["file"], expected) != expected:
                        raise project_pr.Problem(f"the runtime names {row['file']} by another digest than the receipt's scope")
            runtime["deployments"][name]["classpath"] = document["classpath"]
            if result is not None:
                result.setdefault("classpathFrom", {})[name] = {"receipt": document["receipt"], "module": document["module"],
                                                                **({"modules": document["modules"]} if document.get("modules") else {}),
                                                                **({"scope": document["scope"]} if document.get("scope") else {}), "exceptions": document["exceptions"]}
    except scopes.Problem as e:
        raise project_pr.Problem(str(e)) from None
    return runtime


def verify_public_runtime(registered, executed, changes):
    """Only an attested rebuild of the same side's registered archive can change a launch digest."""
    if registered is None:
        return
    if executed.get("deployments") != registered["deployments"]:
        raise project_pr.Problem("the executed classpath order, providers or launch options differ from the registered runtime")
    hashes = registered["sha256"].copy()
    updates = {}
    rebuilt = {(c["side"], c["jar"]): c for c in changes}
    for deployment in registered["deployments"].values():
        for side, order in deployment["classpath"].items():
            for name in order:
                if name not in hashes:
                    raise project_pr.Problem(f"the registered {side} runtime has no digest for {name}")
                sha = hashes[name]
                if change := rebuilt.get((side, Path(name).name)):
                    if change["setupSha256"] != sha:
                        raise project_pr.Problem(f"the rebuilt {side} artifact differs from the registered input {name}")
                    sha = change["executedSha256"]
                if updates.setdefault(name, sha) != sha:
                    raise project_pr.Problem(f"the deployments bind different archive bytes to {name}")
    if executed != {**registered, "sha256": {**hashes, **updates}}:
        raise project_pr.Problem("the executed JDK, dependency or artifact identity differs from the registered runtime")


def ordered_inputs(root, pair, plan, handoff):
    """The project agent's launch order, with setup's actual artifact identities in that order."""
    route = plan["route"]
    task = route_task(plan, handoff)
    if not task:
        raise project_pr.Problem("recover the setup task for the original launch order")
    jars = original_jars(handoff, task)
    asset = within(root, route["asset"])
    launches = {}
    if route["kind"] == "numbered-target":
        target = load(asset / "target.json")
        captures = target["preparation"].get("capturedBuilds", {})
        sides = {}
        for side, revision in handoff["revisions"].items():
            alias = target_side(target, side, revision)
            capture = load(within(asset, captures[alias]))
            if capture["recipe"]["commit"] != revision:
                raise project_pr.Problem("the target's build record names another revision")
            rows = capture["artifacts"]
            originals = {r["sha256"] for r in rows if r["role"] == "original"}
            if not originals or not originals <= {r["sha256"] for r in jars[side]}:
                raise project_pr.Problem(f"the {side} original classes were prepared from another archive")
            sides[side] = [{"file": r["path"], "role": r["role"], "sha256": r["sha256"]} for r in rows]
        launches["pins"] = sides
    elif "runtimeSha256" in route or (asset / "runtime.json").is_file():
        runtime = pinned_runtime(root, plan) if "runtimeSha256" in route else load(asset / "runtime.json")
        runtime = scoped_runtime(root, runtime, task, jars)
        selected = {c["id"]: c["deployment"] for c in plan.get("claims", []) if "deployment" in c}
        if selected or (asset / "comparison.json").is_file():
            trials = load(asset / "comparison.json").get("questions", [])
            requested = {q["id"]: q["deployment"] for q in trials if "deployment" in q}
            if requested != selected or any(not isinstance(d, str) or d not in runtime["deployments"] for d in selected.values()):
                raise project_pr.Problem("the caller and its claims must select the same registered deployments")
        for name, deploy in runtime["deployments"].items():
            launches[name] = {}
            for side, order in deploy["classpath"].items():
                built = {r["name"]: r["sha256"] for r in jars[side]}
                if len(built) != len(jars[side]):
                    raise project_pr.Problem(f"capture the full module paths for duplicate {side} artifact names")
                launches[name][side] = [
                    {"file": path, "role": "original" if Path(path).name in built else "dependency",
                     "sha256": built.get(Path(path).name) or runtime["sha256"][path]} for path in order]
    else:
        recorded = next((o["contents"]["sides"] for o in task["outputs"] if "sides" in o["contents"]), {})
        if set(recorded) != {"parent", "fix"}:
            raise project_pr.Problem("capture the ordered runtime classpath in the build task or the case's runtime.json")
        launches["pins"] = {s: [{"file": a["name"], "sha256": a["sha256"]} for a in row["classpath"]]
                            for s, row in recorded.items()}
    return {"schema": "project-original-deployment/v1", "url": pair["url"], "revisions": handoff["revisions"],
            "inputLockSha256": handoff["lockSha256"], "jdk": handoff["jdk"],
            "readiness": task["receiptKey"], "setupJob": task["job"], "orderedClasspaths": launches}


def added_file(diff, name):
    """A v2 collector can retain a small newly created file entirely in changes.diff."""
    header = b"--- /dev/null\n+++ b/" + name.encode() + b"\n"
    if header not in diff:
        return None
    lines = iter(diff.split(header, 1)[1].splitlines(keepends=True))
    hunk = re.fullmatch(rb"@@ -0,0 \+1(?:,(\d+))? @@\n", next(lines, b""))
    if not hunk:
        return None
    count = int(hunk[1] or b"1")
    contents = [next(lines, b"") for _ in range(count)]
    if not all(line.startswith(b"+") for line in contents):
        return None
    data = b"".join(line[1:] for line in contents)
    return data.removesuffix(b"\n") if next(lines, b"").startswith(b"\\ No newline") else data


class JobOutput:
    def __init__(self, root, job, result=None):
        if not re.fullmatch(r"[A-Za-z0-9._-]+", job):
            raise project_pr.Problem("invalid job identifier in evidence")
        self.root = root
        self.commit = (result or {}).get("commit") if (result or {}).get("where") == "other-head" else None
        from records import layout
        for shape in ("flat", "shards"):
            self.directory = Path(layout.result_rel(job, shape))
            data = self.read(self.directory / "result.json")
            if data:
                break
        if not data:
            raise project_pr.Problem(f"collect the receipt for job {job}")
        self.raw = data
        self.receipt = json.loads(data)
        if self.receipt["id"] != job:
            raise project_pr.Problem(f"receipt belongs to another job than {job}")
        self.outputs = {item["path"]: item for item in self.receipt["outputs"]}
        self.diff = None

    def read(self, path):
        if not job_setup.inside(str(path)):
            raise project_pr.Problem(f"invalid evidence path {path}")
        if self.commit:
            return job_setup.shown(self.commit, str(path))
        p = self.root / path
        return p.read_bytes() if p.is_file() else None

    def output(self, name):
        item = self.outputs.get(name)
        if not item or not item.get("sha256") or not job_setup.inside(name):
            raise project_pr.Problem(f"{self.receipt['id']} records no output digest for {name}")
        # A collector patch has no content hunk for a newly created, empty stream.
        if item.get("bytes") == 0 and item["sha256"] == digest(b""):
            return b""
        # A later result can replace the applied file. Only the collector's own digest decides.
        for path in (self.directory / "outputs" / name, Path(name)):
            data = self.read(path)
            if data is not None and digest(data) == item["sha256"] and len(data) == item["bytes"]:
                return data
        if self.diff is None:
            if self.receipt.get("changesDiff") == "changes.diff.gz":
                try:
                    self.diff = gzip.decompress(self.read(self.directory / "changes.diff.gz") or b"")
                except (EOFError, OSError, zlib.error) as exc:
                    raise project_pr.Problem(f"{self.receipt['id']}: recover the intact compressed collector patch") from exc
            else:
                self.diff = self.read(self.directory / "changes.diff") or b""
        data = added_file(self.diff, name)
        if data is not None and digest(data) == item["sha256"] and len(data) == item["bytes"]:
            return data
        raise project_pr.Problem(f"{self.receipt['id']}: recover the original output {name} at its recorded digest")


def pinned_setup(root, pair, source, view):
    request = job_setup.load(within(root, source["request"]))
    lock = job_setup.read_lock(request, source["request"], view)
    folder = Path(job_setup.folder_of(request))
    if lock["state"] != "pinned":
        raise project_pr.Problem("setup must resolve its blocked input lock")
    case = next((c for c in request["cases"] if c["case"] == source["case"]), None)
    if not case:
        raise project_pr.Problem(f"the setup request is missing its registered case {source['case']}")
    revisions = {"parent": pair["before"], "fix": pair["after"]}
    locked = {c["as"]: entry["commit"] for entry in lock["entries"] if entry["kind"] == "revision"
              and entry["source"] == case["source"] for c in entry["cases"] if c["case"] == case["case"]}
    if locked != revisions or case.get("revisions") != revisions or case.get("pullRequest", "").lower() != pair["url"]:
        raise project_pr.Problem("the setup case, input lock and PR must identify the same two revisions")
    return request, lock, case, folder


def handoff(root, pair, view, *, role_source=None, jdk_id=None):
    import project_environment

    directory = root / project_pr.folder(pair)
    plan_path = directory / "plan.json"
    if not role_source and plan_path.is_file() and load(plan_path).get("route", {}).get("kind") == "lean-kernel":
        import lean
        plan, reg, _ = lean.plan_at(plan_path.resolve())
        key = reg["readiness"]
        operation = load(within(root, "verification/readiness/" + key + ".json"))
        if job_setup.readiness.key(operation) != key:
            raise project_pr.Problem("the Lean input operation differs from its registered identity")
        revisions = operation["describes"]["revisions"]
        if any(revisions.get(side.get("release", name)) != side["revision"] for name,side in reg["sides"].items()):
            raise project_pr.Problem("the Lean readiness operation belongs to another release pair")
        entry = next((r for r in view.get("readiness",[]) if r.get("key") == key),None)
        ready = job_setup.receipt_of(key,entry,view)
        if not ready or ready.get("state") != "ready" or job_setup.shows_ready(ready,key,operation["level"]):
            raise project_pr.Problem("restore or resolve the registered Lean readiness operation " + key)
        return {"schema":"project-lean-setup/v1","url":pair["url"],"revisions":plan["revisions"],"key":key,
                "level":ready["level"],"bundleSha256":ready["bundle"]["digest"],
                "inputs":operation["lock"],"resolvedBy":ready["resolvedBy"]}
    routing = project_routing.checked(directory, pair)
    if routing and routing["decision"] == "scope":
        registered_plan(directory, pair)
        return project_routing.source_handoff(directory, pair)
    if routing and routing["decision"] == "open":
        raise project_pr.Problem(routing["firstBlocker"])
    source = role_source or pair["setup"]
    request, lock, case, folder = pinned_setup(root, pair, source, view)
    revisions = {"parent": pair["before"], "fix": pair["after"]}
    directory = root / project_pr.folder(pair)
    plan_path = directory / "plan.json"
    declaration = load(plan_path) if not role_source and plan_path.is_file() else {}
    alternative = declaration.get("sourceSetup")
    environments = declaration.get("environments", {}) if routing else {}
    launcher = environments.get("observation") or environments.get("checker", {})
    if not role_source and routing and declaration and not alternative:
        if launcher:
            alternative = project_environment.runtime_setup(root, pair, source, launcher)
    original = {}
    if alternative and alternative != source:
        registered_plan(directory, pair)
        if alternative.get("case") != source["case"]:
            raise project_pr.Problem("the supplemental setup must identify the same project case")
        original = {"originalSetup": {"request": source["request"], "case": source["case"],
                    "record": str(folder / "setup-record.json"), "lock": str(folder / "input-lock.json"),
                    "lockSha256": digest(within(root, folder / "input-lock.json").read_bytes())}}
        source = alternative
        request, lock, case, folder = pinned_setup(root, pair, source, view)
    record = load(within(root, folder / "setup-record.json"))
    tools = {entry["id"]: entry for entry in lock["entries"] if entry["kind"] == "jdk"}
    build_id = "tool:" + case.get("jdk", "")
    jobs = {j["id"]: j for j in view["jobs"]}
    operations = {r["task"]: r for r in job_setup.planned(request, lock) if r["case"] == case["case"]}
    copies = job_setup.copies_of(case)
    ready = []
    receipts = {}
    for row in record["ready"]:
        if row["case"] != case["case"] or row.get("level") == "released-input":
            continue
        if operations.get(row["task"], {}).get("key") != row["key"]:
            raise project_pr.Problem(f"{row['task']}: the receipt belongs to another pinned operation")
        receipt = job_setup.receipt_of(row["key"], jobs.get(row["job"]["id"]), view)
        why = job_setup.shows_ready(receipt or {}, row["key"], row["level"])
        if why:
            raise project_pr.Problem(f"{row['task']}: {why}")
        receipts[row["key"]] = receipt
        job = row["job"]["id"]
        result = JobOutput(root, job, jobs.get(job, {}).get("result"))
        inputs = []
        for name in result.outputs:
            if name.endswith(("/artifacts-parent.json", "/artifacts-fix.json", "/deployment.json")):
                data = result.output(name)
                inputs.append({"path": name, "sha256": digest(data), "contents": json.loads(data)})
        ready.append({"task": row["task"], "level": row["level"], "operation": row["operation"],
                      "receipt": row["receipt"], "receiptKey": row["key"], "job": job, "jobStatus": result.receipt["status"],
                      "jobReceiptSha256": digest(result.raw), "testsExecuted": row.get("testsExecuted"), "outputs": inputs,
                      **({"testScope":row["testScope"]} if row.get("testScope") else {}),
                      # What the setup record says a review that uses this task must repeat: the build's own verification
                      # turned off, its build files edited, an input that is a reconstruction.
                      **({"conditions": row["conditions"]} if row.get("conditions") else {}),
                      # Where the task's steps put the archives they keep, when the setup record says so (VF-110).
                      **({"staged": row["staged"]} if row.get("staged") else {}),
                      # `expand`'s copy of the template's step under a name the plan looks it up by: the gate holds
                      # it to the plan's role as it holds a mapped task (project_environment.served).
                      **({"fromPlan": True} if row["task"] in copies else {})})
        reference = within(root, row["receipt"])
        summary = load(reference) if reference.is_file() else {}
        if summary.get("metadata"):
            extra = set()
            runtime = pinned_runtime(root, declaration) or {}
            for deployment in runtime.get("deployments", {}).values():
                selection = deployment.get("classpath", {}).get("receipt", {})
                extra.update(path for path, reason in selection.get("extra", []))
                extra.update(path for what, path, reason in selection.get("replace", []))
            ready[-1]["workerReceipt"] = worker_receipt(summary, receipt, extra=extra)
    if not ready:
        raise project_pr.Problem(f"prepare the original build for {case['case']} with jobs/setup.py add")
    serves = [{k: m[k] for k in ("planTask", "task", "by", "why", "at", "event") if k in m} for m in case.get("serves") or []]
    for mapping in serves:
        # A mapping is `setup.py map`'s record, named by the request's entry: one typed into the request has none.
        if why := job_setup.mapping_unrecorded(root / folder, case["case"], mapping):
            raise project_pr.Problem(f"the setup is not complete: {why}")
    selected_id = jdk_id or launcher.get("jdkId")
    if not selected_id and launcher.get("match") in ("exact", "compatible"):
        name = launcher.get("task")
        if not name:
            raise project_pr.Problem("the launcher needs a named setup task in the plan")
        if not any(t["task"] == name for t in ready):
            name = next((m["task"] for m in serves if m["planTask"] == name), name)
        if any(t["task"] == name for t in ready):
            held = operations.get(name, {}).get("operation", {}).get("lock", {}).get("entries")
            if not isinstance(held, list):
                raise project_pr.Problem(f"{name}: the launcher task has no pinned inputs")
            selected_id = project_environment.exact_task_jdk(launcher, build_id, tools.values(), held)
    selected_id = selected_id or build_id
    if selected_id not in tools:
        raise project_pr.Problem(f"setup must pin the installed JDK used by this case: {selected_id}")
    jdk = tools[selected_id]
    separate_build = not role_source and selected_id != build_id and build_id in tools
    if separate_build or role_source or launcher.get("jdkId"):
        for task in ready:
            task["lockedTools"] = operations[task["task"]]["operation"]["lock"]["entries"]
    prepared = {"schema": "project-setup-handoff/v1", "url": pair["url"], "revisions": revisions, "setup": source, **original,
            "lock": str(folder / "input-lock.json"), "lockSha256": digest((root / folder / "input-lock.json").read_bytes()),
            "jdk": {"id": jdk["id"], "path": jdk["path"], "treeSha256": jdk["tree"]["sha256"]}, "tasks": ready,
            # The tasks of the plan that the setup serves under another name, as it recorded them (`jobs/setup.py map`).
            **({"serves": serves} if serves else {})}
    if separate_build:
        build = tools[build_id]
        prepared["buildJdk"] = {"id": build_id, "path": build["path"], "treeSha256": build["tree"]["sha256"]}
    if not role_source and plan_path.is_file():
        # A setup lands as complete only when it accounts for every task its plan names (VF-108): a task of that
        # name, or a mapping to a ready task whose receipt meets the role. What is missing is said with both names,
        # here, where the setup lands, and not first by the proof stage's gate.
        left = job_setup.incomplete(job_setup.plan_coverage(
            declaration, {t["task"]: {"key": t["receiptKey"], "level": t["level"]} for t in ready}, [t["name"] for t in case.get("tasks") or []], serves,
            receipts.get,
            job_setup.revision_named(directory),
            # Why a task that was asked for is not ready, as the setup record says it.
            {w["task"]: (f"withheld at the {w['stage']} stage, {w.get('outcome')}: " if w.get("stage") else "") + str(w.get("why") or "no readiness yet")
             for w in record.get("withheld") or [] if w.get("case") == case["case"] and w.get("task") and w.get("stage") != "plan"},
            copies))
        if left:
            raise project_pr.Problem("the setup is not complete: " + "; ".join(row["why"] for row in left))
    if not role_source and routing and plan_path.is_file():
        plan = registered_plan(directory, pair)
        for role, need in plan.get("environments",{}).items():
            if role in ("observation", "checker") and need.get("jdkId") == jdk["id"] and not need.get("setup"):
                continue  # These roles use the actual launcher below, checked against the task's tool lock.
            if need.get("setup") or need.get("jdkId"):
                if role not in ("compile","upstream-test"):
                    raise project_pr.Problem("the observation and checker must use the job's original deployment JDK")
                child = handoff(root,pair,view,role_source=need.get("setup") or source,jdk_id=need.get("jdkId"))
                prepared.setdefault("roleHandoffs",{})[role] = child
        gate = project_environment.admission(root,pair,plan,prepared)
        if prepared.get("roleHandoffs") or gate["blocked"]:
            prepared["roleAdmission"] = gate
    if declaration.get("firstEvidence") and not declaration.get("route"):
        # An archived receipt is reopened at publication. Keep the authenticating inventory references
        # instead of copying all ZIP-member digests of the same family into every receiving comparison.
        for task in prepared["tasks"]:
            task["outputs"] = [{k:v for k,v in output.items() if k != "contents"} for output in task["outputs"]]
        prepared["inventoryByReceipt"] = True
    return prepared


def refusal(prepared):
    """Why the proof stage would admit no claim on the setup handoff PREPARED, or None: the first reason of the
    gate the handoff itself records (`roleAdmission`: project_environment.admission) when it leaves no claim
    eligible. It is what proof_line.handoff refuses at the start of the domain phase, read where the setup lands."""
    gate = (prepared or {}).get("roleAdmission") or {}
    if gate.get("blocked") and not gate.get("eligible"):
        return next(iter(gate["blocked"].values()))
    return None


def write_handoff(root, pair, view):
    """Write a comparison's setup handoff as a setup's landing does: `handoff.json` when the setup is verified and
    accounts for every task its plan names, else `setup-stop.json` with the first blocker. Returns the file written,
    relative to the checkout. The re-check of an entry that waits on its setup calls it too: after a short setup
    cycle (a task added, a mapping recorded, the plan revised) the handoff is written from the setup's record as it
    stands, and the entry needs no new setup."""
    case = root / project_pr.folder(pair)
    try:
        document, destination = handoff(root, pair, view), case / "handoff.json"
    except (OSError, ValueError, KeyError, job_setup.Problem) as exc:
        document = {"url": pair["url"], "setup": pair["setup"], "stoppedAt": "setup", "firstBlocker": str(exc)}
        destination = case / "setup-stop.json"
    write(destination, document)
    return str(destination.relative_to(root))


def work_key(root, directory, *, record=None):
    inputs = project_inputs.checkout(root, directory)
    if record is not None:
        record.update(inputs)
    return project_inputs.work_key(inputs)


def job_manifest(root, pair):
    directory = project_pr.folder(pair)
    plan = registered_plan(root / directory, pair)
    check_readback_pins(root, plan)
    if plan.get("route", {}).get("kind") == "lean-kernel":
        import lean
        return lean.manifest((root / directory / "plan.json").resolve())
    ready = load(root / directory / "handoff.json")
    routing = project_routing.checked(root / directory, pair)
    if routing and routing["decision"] in ("scope", "open"):
        raise project_pr.Problem(routing["firstBlocker"] or "source scope is complete without a proof job")
    if plan.get("route", {}).get("kind") not in ("public-comparison", "numbered-target"):
        raise project_pr.Problem("select a numbered target or an original public comparison for the registered claim")
    task = route_task(plan, ready)
    if not task:
        raise project_pr.Problem("request the missing setup task with jobs/setup.py add (or map the plan's task to a ready one with jobs/setup.py map) "
                                 "and refresh the project handoff")
    # The job's own first step refuses the same: said here, it costs no job.
    import case_helpers
    try:
        case_helpers.refuse_ambiguous(root, root / directory)
    except case_helpers.Problem as exc:
        raise project_pr.Problem(str(exc)) from None
    import project_schedule_cover
    worker_schedules = project_schedule_cover.is_worker_execution(plan)
    schedule_opts = None
    if worker_schedules:
        project_schedule_cover.validate_worker_registration(root, root / directory, plan)
        schedule_opts = project_schedule_cover.worker_route_options(plan)
    formal = plan["route"]["kind"] == "numbered-target"
    native = plan["route"].get("formalAttempt")
    checker = formal or bool(native)
    if routing:
        import project_environment
        gate = project_environment.admission(root, pair, plan, ready)
        if not gate["eligible"]:
            raise project_pr.Problem(next(iter(gate["blocked"].values()), "no eligible question in the registered domain"))
        if native and not formal:
            checker = native["claim"] in gate["eligible"]
    # The source-only route rechecks the locked reads and both output digests inside the checker job.
    # Every other fresh checkout can rebuild from its dependency bundle in an empty job home.
    needs = ([{"job": task["job"]}] if plan["route"].get("sourceOnly") else
             [{"readiness": task["receiptKey"]}])
    inputs = {}
    key = work_key(root, root / directory, record=inputs)
    command = f"python3 llm-dlc/tools/project_worker.py {directory} {key}"
    spec = {"title": f"Review {pair['url']} on the pinned {pair['kind']} change", "description": plan["summary"],
            "purpose": "verify" if checker else "test", "workload": "verification" if checker else "generic",
            "case": pair["entry"], "labels": {"capability": ["jvmcontract:prove", "target:replay"] if formal else ["public:jvm"]},
            "requires": ["java", "javac", "jvmcontract"] if checker else ["java", "javac"], "needs": needs,
            "projectWork": {"directory": str(directory), "key": key, "inputs": inputs},
            "environment": {"network": "none"}, "resources": {"cpus": 3, "memory": "6G", "duration": "10m"},
            "steps": [{"name": "Check registered project claims", "run": command, "phase": "proof" if formal else "other"}],
            "outputs": [str(directory / "runs")],
            "expected": "Fresh original-JVM or checker records for the registered claims, including any first blocker."}
    registration = root / directory / "caller-target.json"
    if native and checker and registration.is_file() and load(registration).get("schema") == "project-caller-target/v2":
        spec["labels"]["capability"] = ["jvmcontract:prove", "target:replay"]
        spec["steps"][0].update(name="Qualify the registered caller target on both original deployments", phase="proof")
        spec["expected"] = "A target receipt on each side with the registered bound, original caller bytecode and independent JVM controls."
    elif native and checker and not formal:
        import project_formal_predicate
        if project_formal_predicate.validate_registration(root, plan) is not None:
            spec["labels"]["capability"] = ["public:jvm", "jvmcontract:prove"]
        public = load(within(root, plan["route"]["asset"]) / "comparison.json")
        if any(q["id"] == native["claim"] for q in public["questions"]):
            raise project_pr.Problem(f"register the native predicate separately from the public readback {native['claim']!r}: "
                                     "the publisher needs one verdict per claim and revision")
    if worker_schedules and schedule_opts is not None:
        # Make the minimum runner capability visible even to a pre-schedule reader.
        spec["projectWork"]["reader"] = "schedule-cover/v1"
        spec["labels"]["capability"] = list(dict.fromkeys([*spec["labels"]["capability"], "schedule-coverage:schedule-explorer"]))
        spec["resources"] = schedule_opts["resources"]
        spec["steps"][0]["timeout"] = f"{schedule_opts['timeoutSeconds']}s"
        spec["expected"] = (
            "Fresh original-JVM observations and registered schedule-cover explorations on each eligible side, "
            "with receipts, compressed run records, independent schedule_cover.py verification, and any first blocker."
        )
    selection = plan.get("verificationBatch") or {"name": pair["entry"] + "-proof", "row": "review"}
    row = {"row": selection["row"], "override": spec}
    manifest = {"schema": "itl-job-batch/v1", "batch": selection["name"], "created": pair["submittedAt"],
                "title": spec["title"], "template": {}, "rows": [row]}
    if pair.get("parentPhase") == "domain":
        import run_record
        parent = pair.get("parentRun")
        registration = directory / "comparison.json"
        raw = within(root, registration).read_bytes()
        if (not isinstance(parent, str) or not run_record.NAME.fullmatch(parent)
                or digest(raw) != inputs.get(str(registration)) or json.loads(raw) != pair):
            raise project_pr.Problem("project parent differs from the pinned domain registration")
        # Carry the owner on each row as well as the header so joining
        # individual manifests cannot give another domain the first row's owner.
        manifest["submitted"] = {"run": "single-" + parent, "phase": "domain"}
        row["projectParent"] = parent
    return manifest
