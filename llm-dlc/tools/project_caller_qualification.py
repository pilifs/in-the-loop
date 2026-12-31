"""Bind a standard target's caller fixture and upstream dependencies back to a frozen PR obligation."""
import json
from pathlib import Path
from types import SimpleNamespace

from project_evidence import JobOutput, digest, exhausted_unwinding, job_setup, load, original_jars, pinned_runtime, route_task, scoped_runtime, task_receipt, within
from project_pr import Problem, run_name
from targets import interfaces, route, workflow, workflow_ingest
from accept import same_target
import example_build as build
import result_format


def checked(value, reason):
    if not value:
        raise Problem("caller target: " + reason)


def previous_bounds(anchor):
    """A registered retry may increase loop unwinding while keeping the input domain and array bound."""
    current = anchor["bounds"]
    if anchor["schema"] == "project-caller-target/v1":
        return current
    checked(anchor["schema"] == "project-caller-target/v2", "unknown target registration")
    prior = anchor.get("previousBounds", {})
    keys = {"unwind", "maxArrayLength"}
    checked(isinstance(prior, dict) and isinstance(current, dict) and set(prior) == set(current) == keys
            and all(type(n) is int and n > 0 for b in (prior, current) for n in b.values())
            and current["maxArrayLength"] == prior["maxArrayLength"] and current["unwind"] >= prior["unwind"]
            and isinstance(anchor.get("reason"), str) and anchor["reason"].strip(),
            "register the prior bounds and the reason for retaining or increasing only the unwind limit")
    return prior


def covers_offer(anchor, earlier):
    """A registered retry takes at least the bound its earlier strict receipt offered. That receipt names each loop
    whose unwinding ran out and, where the trip count is a constant, the `--unwind` that covers it
    (project_evidence.exhausted_unwinding). A retry below it would run out at the same loop again. A receipt that
    offers none (written before 2026-12-04, or a loop with no constant trip count) asks nothing here."""
    _, offered = exhausted_unwinding(next(iter(earlier.get("verdicts") or []), None))
    checked(anchor["schema"] != "project-caller-target/v2" or offered is None or anchor["bounds"]["unwind"] >= offered,
            f"the earlier strict receipt names an exhausted unwinding that --unwind {offered} covers: register at least that bound")
    return offered


def check_original_classpath(root, plan, handoff, side, measured):
    """Bind the exact native launch to the registered deployment and its preparation."""
    task = route_task(plan, handoff)
    checked(task is not None, "the caller target's route task has no prepared task in the setup handoff")
    jars = original_jars(handoff, task)
    manifest = pinned_runtime(root, plan)
    if manifest is None:
        checked({r["sha256"] for r in measured} == {r["sha256"] for r in jars[side]}, "caller or original library bytes differ")
        return
    runtime = scoped_runtime(root, manifest, task, jars)
    order = (runtime["deployments"].get("pins") or {}).get("classpath", {}).get(side)
    checked(order and all(p in runtime["sha256"] for p in order)
            and measured == [{"file": p, "sha256": runtime["sha256"][p]} for p in order],
            "native classpath differs from the registered pins deployment")
    originals = {f"{side}/{r['name']}": r["sha256"] for r in jars[side]}
    checked(any(p in originals for p in order) and
            all(runtime["sha256"][p] == originals[p] for p in order if p in originals),
            "the pins deployment needs its original setup archive bytes")
    dependencies = [r for r in measured if r["file"] not in originals]
    if dependencies:
        ready = task_receipt(root, task)
        resolver = JobOutput(root, ready["resolvedBy"]["job"])
        checked(ready == json.loads(resolver.output(task["receipt"])), "the prepared dependency receipt differs from its collector")
        files = {(Path(f["path"]).name, f["sha256"]) for f in ready["bundle"]["files"]}
        checked(all((Path(r["file"]).name, r["sha256"]) in files for r in dependencies),
                "a registered dependency is absent from the prepared bundle")


def qualify(root, directory, row, plan, handoff, raw, attempt, history, previous, *, output=None):
    """The caller is the fixture's original artifact. Its dependency is the actual upstream JAR."""
    side, claim_id, job = row["side"], row["claim"], raw["job"]
    formal = plan["route"]["formalAttempt"]
    registered = next(c for c in plan["claims"] if c["id"] == claim_id)
    checked(side in ("parent", "fix") and claim_id == formal["claim"] and previous
            and previous.get("observations"), "unregistered side or missing prior original-JVM readback")
    anchor_path = directory / "caller-target.json"
    anchor_bytes = anchor_path.read_bytes()
    checked(digest(anchor_bytes) == raw["qualificationSha256"] and job_setup.shown(
        attempt["sourceCommit"], anchor_path.relative_to(root).as_posix()) == anchor_bytes, "target registration differs from the job source")
    anchor = load(anchor_path)
    prior_bounds = previous_bounds(anchor)
    checked(anchor["url"] == plan["url"]
            and anchor["revisions"] == plan["revisions"] == handoff["revisions"] and anchor["claim"] == claim_id
            and anchor["planSha256"] == raw["planSha256"] and anchor["handoffSha256"] == raw["handoffSha256"]
            and all(anchor[k] == registered[k] for k in ("domain", "control", "falsifier")), "comparison or registered scope differs")
    native = anchor["previousReceipts"][side]
    checked(any(a["job"] == anchor["sourceJob"] and a.get("status") == "passed" and
                a.get("receiptSha256") == anchor["sourceJobReceiptSha256"] for a in history), "unbound prior job")
    expected_raw = (Path("runs") / anchor["sourceJob"] / ("native-" + side + ".json")).as_posix()
    checked(native["path"] == previous.get("receipt") == expected_raw, "prior native receipt belongs to another attempt")
    old = within(directory, native["path"])
    checked(digest(old.read_bytes()) == native["sha256"], "prior native receipt changed")
    raw_native = load(old)
    covers_offer(anchor, raw_native)
    asset = within(root, plan["route"]["asset"])
    for name, sha in anchor["targetInputs"].items():
        path = within(asset, name)
        checked(digest(path.read_bytes()) == sha and job_setup.shown(
            attempt["sourceCommit"], path.relative_to(root).as_posix()) == path.read_bytes(), "frozen target input differs: " + name)
    sources = sorted((asset / "caller").rglob("*.java"))
    checked(sources and all(p.relative_to(asset).as_posix() in anchor["targetInputs"] for p in sources)
            and digest(b"".join(p.read_bytes() for p in sources)) == anchor["callerSha256"],
            "source of the case-owned caller changed")
    name, ident = anchor["tasks"][side], row["execution"]
    checked(row["task"] == name and row["receipt"] == f"receipts/{name}/{ident}/result.json", "unexpected task receipt")
    out = within(directory, output if output is not None else "runs/" + job)
    path = within(out, row["receipt"])
    execution = path.parent.parent / "executions" / ident
    event = load(execution / "attempt.json")
    receipt, frozen = load(path), load(path.parent / "plan.json")
    inputs = frozen["inputs"]
    claim = inputs["claim"]
    checked(event["id"] == ident and event.get("job") == job and event["task"] == name and
            frozen["key"] == workflow.canonical_digest(inputs) and inputs["task"] == name and inputs["revisions"] == [side],
            "execution or task key differs")
    comparison = load(directory / "comparison.json")
    checked(inputs["example"] == receipt["claim"]["example"] == comparison["entry"] == run_name(comparison),
            "target belongs to another project comparison")
    checked(claim["sha256"] == digest(within(asset, claim["file"]).read_bytes())
            and claim["statement"] == registered["statement"] and claim["assert"] == formal["assert"]
            and claim["assume"] == formal["assume"] and claim["bounds"] == anchor["bounds"], "property or bounds changed")
    # The original direct checker did not write a target receipt. Preserve its actual options as the cross-check.
    argv = raw_native["argv"]
    for flag, expected in (("--engine", "native"), ("--gaps", "strict"), ("--unwind", str(prior_bounds["unwind"])),
                           ("--max-array-length", str(prior_bounds["maxArrayLength"])), ("--assume", formal["assume"]),
                           ("--assert", formal["assert"])):
        checked(argv.count(flag) == 1 and argv[argv.index(flag) + 1] == expected, "prior invocation differs at " + flag)
    checked(receipt["format"] == 2 and receipt["conclusion"]["claim"] == receipt["claim"]["id"]
            and receipt["conclusion"]["attempt"] == ident and
            receipt["claim"]["target"]["revisions"] == {side: workflow_ingest.git_tree_id(asset / "caller")},
            "result belongs to another caller tree or attempt")
    try:
        build.check_result(path.parent, result_format.view(receipt))
    except SystemExit as error:
        raise Problem(f"caller target: invalid result bundle: {error}") from None
    records = load(path.parent / "records/execution.json")["records"]
    verifier, = [r["identities"] for r in records if r["kind"] == "verifier" and r["status"] == "exited"]
    control, = [r for r in records if r["kind"] == "jvm-control" and r["status"] == "exited" and r["exitCode"] == 0]
    order = verifier["classpath"][side]
    original, = [a for a in order if a["role"] == "original"]
    deps = [a["sha256"] for a in order if a["role"] == "dependency"]
    runtime = [r["sha256"] for r in raw_native["classpath"]]
    checked([r["role"] for r in order] == ["original", *(["dependency"] * len(runtime))]
            and original["sha256"] == row["callerSha256"] and row["callerClasses"] == raw_native["callerClassSha256"] == native["callerClasses"]
            and raw_native["classpath"] == native["classpath"] and deps == runtime, "caller or original library bytes differ")
    check_original_classpath(root, plan, handoff, side, raw_native["classpath"])
    ci = control["identities"]
    target = load(asset / "target.json")
    task_spec = next(t for t in target["tasks"] if t["id"] == name)
    fixture = target["history"]["revisions"][side]
    checked(fixture["fixture"] == "caller" and fixture["compileLibraries"] == fixture["runtimeLibraries"],
            "the checker and JVM subjects must be the registered caller and original libraries")
    catalog = load(within(asset, target["preparation"]["libraryCatalog"]))
    libraries = [catalog[k] for k in fixture["runtimeLibraries"]]
    checked([lib["sha256"] for lib in libraries] == deps and all(lib["commit"] == handoff["revisions"][side]
            for lib in libraries), "libraries belong to another upstream revision")
    checked(argv[1:3] == ["prove", formal["entry"]] and same_target(formal["entry"], task_spec["target"])
            and verifier["checkedEntry"] in (task_spec["target"], formal["entry"]),
            "the target does not check the registered caller method")
    binding = verifier["entryBindings"][side]
    caller_class = task_spec["target"].split("#", 1)[0].replace(".", "/") + ".class"
    checked(binding["classSha256"] == native["callerClasses"][caller_class] and binding["loadedFrom"] == original["path"],
            "different caller entry bytecode")
    checked([a for a in ci["classpath"] if a["role"] != "driver"] == order
            and [a["role"] for a in ci["classpath"]].count("driver") == 1 and ci["replay"] == "original-jvm"
            and ci["commit"] == verifier["commits"][side] == "fixture:" + fixture["fixture"]
            and ci["executionId"] == verifier["executionId"] == ident
            and verifier["engine"] == "native" and verifier["gaps"] == "strict"
            and verifier["timeout"] == anchor["seconds"] == int(argv[argv.index("--timeout") + 1])
            and verifier["bounds"] == claim["bounds"],
            "checker, JVM control, entry or original classpath differs")
    locked = next(e for e in load(root / handoff["lock"])["entries"] if e["id"] == handoff["jdk"]["id"])
    checked(all(i["jdkRelease"].get(k) == v for i in (verifier, ci) for k,v in locked["release"].items()), "JDK differs")
    reads = control["observations"]
    expected_origins = {task_spec["target"].split("#", 1)[0]: original["sha256"],
                        **{lib["class"]: lib["sha256"] for lib in libraries}}
    checked(all(r.get("origins") == expected_origins for r in reads), "independent JVM loaded different class origins")
    target_plan = route.resolve(asset, {"id": inputs["example"]}, target, name)
    checked(not isinstance(target_plan, interfaces.Unsupported), "the frozen task cannot be reopened")
    oracle = workflow_ingest.oracle_control(target_plan, target, task_spec)
    checked([[str(r["input"])] for r in reads] == formal["replay"]["inputs"]
            and oracle["sha256"] == ci["inputs"]["oracleSha256"] == anchor["targetInputs"][oracle["path"]]
            and workflow_ingest.read_with_oracle(target_plan, oracle, [SimpleNamespace(observations=reads)]) == [{"problems": []}],
            "independent original-JVM control differs")
    conclusion = receipt["conclusion"]
    status = "unresolved"
    replay = receipt["evidence"].get("replay") or {}
    witnesses = receipt["evidence"].get("counterexamples") or []
    if conclusion["status"] == "established" and conclusion["vacuous"] is False:
        status = "established"
    elif conclusion["status"] == "refuted" and replay.get("reproduced") is True:
        status = "refuted"
    qualified = {"status": status, "receipt": path.relative_to(directory).as_posix(), "job": job,
                 "checkedEntry": verifier["checkedEntry"], "engine": verifier["engine"], "bounds": claim["bounds"],
                 "assume": claim["assume"], "assert": claim["assert"], "upstreamCommit": plan["revisions"][side],
                 "upstreamJars": deps, "callerSha256": row["callerSha256"], "jdk": verifier["jdkRelease"]["JAVA_RUNTIME_VERSION"],
                 "control": registered["control"], "observations": len(reads), "jvmClassOrigins": expected_origins}
    if anchor["schema"] == "project-caller-target/v2":
        checked(all(type(r.get("predicate")) is bool and r["predicate"] == old["value"]
                    for r, old in zip(reads, raw_native["jvmReadbacks"], strict=True)),
                "the target JVM predicates differ from the original JVM readbacks")
        qualified.update(previousBounds=prior_bounds, previousReceipt=native["path"], reason=anchor["reason"])
        if status == "refuted":
            # An interpreter-only replay counts here only if the independent original JVM
            # actually returned false for that same concrete argument.
            inputs = [(w.get("witness") or {}).get("inputs", []) for w in witnesses]
            physical = {r["input"] for r in reads if type(r["input"]) is int and r["predicate"] is False}
            same_input = bool(inputs) and all(len(args) == 1 and args[0].get("type") == "int"
                and type(args[0].get("value")) is int and args[0]["value"] in physical for args in inputs)
            if not witnesses or (replay.get("by") != "jvm" and not same_input):
                status = qualified["status"] = "unresolved"
                qualified["firstOperation"] = "replay the strict counterexample on its original JVM"
            else:
                qualified["counterexamples"] = inputs
                qualified["witnessReplay"] = "checker JVM replay" if replay.get("by") == "jvm" else "independent original JVM control"
    if status == "unresolved":
        qualified.setdefault("firstOperation", receipt["evidence"].get("problem") or conclusion["label"] or "qualify the checker outcome")
    return {**previous, "formalConclusion": "open" if status == "unresolved" else status, "targetQualification": qualified}
