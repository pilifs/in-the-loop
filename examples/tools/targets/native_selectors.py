"""Check a finite int selector by exhaustive native execution of its constant call sites."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import struct
import sys
import tempfile
import time

import checker_output
from targets import case_pack, class_binding, executions, finite_check, interfaces, qualification, recipes
from targets import replay_candidate, route, runtime, runtime_jar, sidecar, workflow, workflow_ingest

PACKAGE = "verificationselectors"


def rule_files():
    """{repository path: sha256} of the files a row's status is decided by: this module's `disposition` and the
    proof output reader it reads the row through."""
    root = Path(__file__).resolve().parents[3]
    files = (Path(__file__).resolve(), Path(checker_output.wire.__file__).resolve())
    return {f.relative_to(root).as_posix(): runtime.sha256(f) for f in files}


def read(path):
    return json.loads(path.read_text())


def case_name(value):
    return f"m{-value}" if value < 0 else f"p{value}"


def bytecode_selectors(data, owner, low, high, entry=None):
    """Read every authorized method from the class itself, including its constant and call target."""
    if (
        runtime_jar.this_class(data) != PACKAGE + "/" + owner
        or runtime_jar.super_class(data) != "java/lang/Object"
        or runtime_jar.interfaces(data)
    ):
        raise ValueError("unexpected selector class identity or hierarchy")
    pool, methods, _ = runtime_jar._declarations(data, with_code=True)
    expected = {(case_name(n), "()I") for n in range(low, high + 1)}
    if set(methods) != expected | {("<init>", "()V")}:
        raise ValueError("the selector class has unexpected methods or a static initializer")
    admitted = []
    for n in range(low, high + 1):
        flags, instructions, handlers = methods[case_name(n), "()I"]
        if flags != 0x0009 or handlers or not instructions:
            raise ValueError("each selector must be public static with one normal return")
        op = instructions[0]
        if 2 <= op <= 8:
            value, stop = op - 3, 1
        elif op in (0x10, 0x11):
            stop = 2 if op == 0x10 else 3
            value = int.from_bytes(instructions[1:stop], "big", signed=True)
        elif op in (0x12, 0x13):
            stop = 2 if op == 0x12 else 3
            tag, encoded = pool[int.from_bytes(instructions[1:stop], "big")]
            if tag != 3:
                raise ValueError("a selector does not load an integer")
            value = int.from_bytes(encoded, "big", signed=True)
        else:
            raise ValueError("the emitted selector is not a constant")
        tail = instructions[stop:]
        if entry is None:
            if value not in (0, 1) or tail != bytes([0xAC]):
                raise ValueError("the complete guard did not fold to a Boolean")
            if value:
                admitted.append(n)
        else:
            if value != n or len(tail) != 4 or tail[0] != 0xB8 or tail[-1] != 0xAC:
                raise ValueError("the specialization is not exactly a constant, static call and int return")
            tag, (cls, nt) = pool[int.from_bytes(tail[1:3], "big")]
            typ, (method, descriptor) = pool[nt]
            member = (
                runtime_jar._class_name(pool, cls).replace("/", "."),
                runtime_jar._utf8(pool, method),
                runtime_jar._utf8(pool, descriptor),
            )
            if tag not in (10, 11) or typ != 12 or member != entry:
                raise ValueError("the constant call does not reach the frozen class and descriptor")
    return admitted


def java_source(name, bodies):
    return "package " + PACKAGE + ";\npublic final class " + name + " {\n" + "\n".join(bodies) + "\n}\n"


def compile_methods(home, work, name, bodies, cp, classes):
    work.mkdir(parents=True, exist_ok=True)
    classes.mkdir(parents=True, exist_ok=True)
    src = work / (name + ".java")
    src.write_text(java_source(name, bodies))
    run = subprocess.run(
        [
            home / "bin/javac",
            "-J-XX:-UsePerfData",
            "-proc:none",
            "-g:none",
            "-cp",
            os.pathsep.join(map(str, cp)),
            "-d",
            classes,
            src,
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if run.returncode:
        raise ValueError(run.stderr[-1200:])
    file = classes / PACKAGE / (name + ".class")
    # The repository ignores .class files. Retain identical bytes under a portable name.
    archived = work / (name + ".jvm-bytecode")
    archived.write_bytes(file.read_bytes())
    return archived


def compiled_calls(home, dest, owner, method, low, high, cp, classes):
    bodies = [
        f"public static int {case_name(v)}() throws Throwable {{ return {owner}.{method}({v}); }}"
        for v in range(low, high + 1)
    ]
    file = compile_methods(home, dest, "Calls", bodies, cp, classes)
    bytecode_selectors(file.read_bytes(), "Calls", low, high, (owner, method, "(I)I"))
    return file


def admission_methods(guard, parameter, low, high):
    if set(re.findall(r"[A-Za-z_$][\w$]*", guard)) != {parameter}:
        raise ValueError("admission must depend only on the int selector")
    bodies = []
    for v in range(low, high + 1):
        ground = re.sub(r"\b" + re.escape(parameter) + r"\b", f"({v})", guard)
        bodies.append(f"public static int {case_name(v)}() {{ return ({ground}) ? 1 : 0; }}")
    return bodies


def admitted_selectors(home, dest, guard, parameter, low, high):
    with tempfile.TemporaryDirectory(prefix="native-selector-guard-") as compiled:
        file = compile_methods(
            home, dest, "Admission", admission_methods(guard, parameter, low, high), [], Path(compiled)
        )
    admitted = bytecode_selectors(file.read_bytes(), "Admission", low, high)
    if not admitted:
        raise ValueError("no admitted selector")
    return admitted, file


def native_case(exe, jdk, cp, compiled, value, bounds, seconds, work, dest):
    method = PACKAGE + ".Calls#" + case_name(value) + "()"
    args = [exe, "prove", method, "--classes", str(compiled)]
    for jar in cp:
        args += ["--classpath", str(jar)]
    args += [
        "--assert",
        "result == 1",
        "--engine",
        "native",
        "--gaps",
        "strict",
        "--unwind",
        str(bounds["unwind"]),
        "--max-array-length",
        str(bounds["maxArrayLength"]),
        "--timeout",
        str(seconds),
        "--work",
        str(work),
        "--json",
    ]
    dest.mkdir(parents=True)
    usage = {}
    status, rc, elapsed = runtime._run_one(
        args,
        work.parent,
        dest / "native.json",
        dest / "stderr",
        seconds + 15,
        env=runtime._verifier_env(jdk),
        usage=usage,
    )
    row = {
        "selector": value,
        "status": "open",
        "target": method,
        "exit": rc,
        "wallSeconds": elapsed,
        "usage": usage,
        "rawSha256": runtime.sha256(dest / "native.json"),
    }
    if status != "exited":
        row["firstBlocker"] = status
        return row
    # Whether the bytes decode and the process ended as `prove` ends are the shared reader's two questions
    # (lib/python/jvmcontract_io.py); whether the one row answers this selector's claim is `disposition`'s.
    decoded, ended = checker_output.wire.read((dest / "native.json").read_text(errors="replace"), "prove", rc, rows=1)
    if not ended.ok:
        row["firstBlocker"] = ("checker returned incomplete JSON" if ended.status == "invalid-output" and not decoded.ok
                               else ended.reason)
        return row
    (answer,) = decoded.outcomes
    row["wireVersion"] = decoded.versions[0]
    row["status"], reason = disposition(answer, method, bounds, rc)
    row["assumptions"] = (answer.get("stated") or {}).get("assumptions", [])
    if reason:
        row["firstBlocker"] = reason
    return row


def _is(value, expected):
    """Equal and of the same JSON type: in Python True == 1, and a statement is not compared that loosely."""
    return type(value) is type(expected) and value == expected


def disposition(answer, method, bounds, rc):
    """(status, first blocker) of one decoded row for one selector's claim: `established`, `refuted`,
    `needs-jvm-replay` or `open`. Every field a status rests on is read as the type the contract gives it
    (jvmcontract_io.facts): a missing or mistyped one is unknown, and unknown establishes nothing."""
    wire = checker_output.wire
    if not wire.supported_version(answer):
        return "open", f"unsupported checker wire version {answer.get('wire_version')!r}"
    facts = wire.facts(answer)
    if (
        not _is(answer.get("target"), method)
        or answer.get("assume") is not None
        or not _is(answer.get("assert"), "result == 1")
        or not _is(wire.at(answer, "stated", "gap_mode"), "strict")
        or not _is(wire.at(answer, "stated", "checker", "engine"), "native")
        or not _is(wire.at(answer, "stated", "bounds", "unwind"), bounds["unwind"])
        or not _is(wire.at(answer, "stated", "domain", "parameters"), [])
        or not _is(wire.at(answer, "stated", "observations", "exceptions"), "none may be thrown")
        or not _is(wire.at(answer, "search", "properties"), 1)
        or not _is(wire.at(answer, "search", "max_array_length"), bounds["maxArrayLength"])
    ):
        return "open", "the native checker returned a different statement"
    if (
        facts["verdict"] == "verified"
        and facts["complete"] is True
        and facts["vacuity"] == "non-vacuous"
        and facts["proof"]
        and rc == 0
    ):
        return "established", None
    elif (
        facts["verdict"] == "violation"
        and rc == 1
        and answer.get("counterexample")
        and facts["reproduced"] is True
    ):
        if facts["replayedBy"] == "jvm":
            return "refuted", None
        if facts["replayedBy"] == "interpreter":
            return "needs-jvm-replay", None
    return "open", wire.text(answer.get("problem")) or wire.text(answer.get("output")) or str(answer.get("verdict"))


def selector_batch(exe, jdk, cp, owner, method, parameter, guard, lo, hi, bounds, seconds, root,
                   task_dir, shared_dir, cases, workers):
    """Ask the Rust emitter for a complete constant call set. Trust a row only after the
    existing bytecode and proof readers independently check the generated files and verdict."""
    task_dir.mkdir(parents=True, exist_ok=True)
    shared_dir.mkdir(parents=True, exist_ok=True)
    def invoke(emit_only):
        scratch = root / ("emit" if emit_only else "prove")
        scratch.mkdir(parents=True)
        request = scratch / "request.json"
        request.write_text(json.dumps(dict(schema="jvmcontract-batch/v1", kind="selectors", lo=lo, hi=hi, emit_only=emit_only)))
        argv = [exe, "prove", f"{owner}#{method}(int)", "--classes", str(cp[0])]
        for jar in cp[1:]:
            argv += ["--classpath", str(jar)]
        argv += ["--engine", "native", "--gaps", "strict", "--assume", guard, "--assert", "result == 1",
                 "--unwind", str(bounds["unwind"]), "--max-array-length", str(bounds["maxArrayLength"]),
                 "--batch-json", str(request), "--batch-jobs", str(workers), "--timeout", str(seconds),
                 "--work", str(scratch / "work"), "--json"]
        usage = {}
        stdout, stderr = scratch / "batch.json", scratch / "stderr"
        status, rc, elapsed = runtime._run_one(argv, scratch, stdout, stderr, (hi - lo + 1) * seconds + 30,
                                                 env=runtime._verifier_env(jdk), usage=usage)
        if status != "exited" or rc not in (0, 1):
            raise ValueError(f"selector batch {status}, exit {rc}: {stderr.read_text()[-400:]}")
        answer = read(stdout)
        if answer.get("schema") != "jvmcontract-batch-result/v1":
            raise ValueError("unknown selector batch format")
        info = answer["partition"]
        if (info["lo"], info["hi"], info["parameter"], info["guard"], info["emitOnly"], info["entry"]) != (
                lo, hi, parameter, guard, emit_only, f"{owner}#{method}(int)"):
            raise ValueError("the requested selector partition changed")
        generated = scratch / "work/specialization" / PACKAGE
        gate = task_dir / "Admission.jvm-bytecode"
        file = shared_dir / "Calls.jvm-bytecode"
        for label, target in [("Admission", gate), ("Calls", file)]:
            raw = (generated / (label + ".class")).read_bytes()
            if hashlib.sha256(raw).hexdigest() != info[label.lower() + "Sha256"] or (target.exists() and target.read_bytes() != raw):
                raise ValueError("changed selector bytecode")
            target.write_bytes(raw)
        bytecode_selectors(file.read_bytes(), "Calls", lo, hi, (owner, method, "(I)I"))
        admitted = bytecode_selectors(gate.read_bytes(), "Admission", lo, hi)
        if not admitted or admitted != info["admitted"]:
            raise ValueError("different or empty selector admission")
        expected = [] if emit_only else [str(n) for n in admitted]
        if [row["id"] for row in answer["items"]] != expected:
            raise ValueError("batch proof coverage differs from admission")
        for row in answer["items"]:
            n = int(row["id"])
            name = PACKAGE + ".Calls#" + case_name(n) + "()"
            raw = json.dumps([row["outcome"]], ensure_ascii=False).encode()
            decoded, completed = checker_output.wire.read(raw.decode(), "prove", row["exit"], rows=1)
            if not completed.ok:
                raise ValueError(completed.reason)
            outcome, = decoded.outcomes
            disposition_name, reason = disposition(outcome, name, bounds, row["exit"])
            if n in cases:
                if cases[n]["status"] != disposition_name:
                    raise ValueError("selector result differs between overlapping guards")
                continue
            dest = shared_dir / "cases" / case_name(n)
            dest.mkdir(parents=True)
            (dest / "native.json").write_bytes(raw)
            (dest / "stderr").write_bytes(b"")
            cases[n] = dict(selector=n, status=disposition_name, target=name, exit=row["exit"],
                            wallSeconds=row["seconds"], usage={}, rawSha256=hashlib.sha256(raw).hexdigest(),
                            wireVersion=decoded.versions[0], assumptions=(outcome.get("stated") or {}).get("assumptions", []))
            if reason:
                cases[n]["firstBlocker"] = reason
        return admitted, gate, file, dict(wall=elapsed, workers=answer["workers"], **usage)

    admitted, gate, file, cost = invoke(bool(cases))
    if any(n not in cases for n in admitted):
        admitted, gate, file, cost = invoke(False)
    return admitted, gate, file, cost


def check(plan, prepared, shared, work, out, exe, seconds, first, max_cases, task_start, workers=1):
    claim = plan.claim
    recipe = recipes.translate(plan)
    if (
        isinstance(recipe, interfaces.Unsupported)
        or plan.kind != "prove"
        or plan.engine != "native"
        or plan.gaps != "strict"
        or (claim.get("assert") or "").strip() != "result == 1"
        or claim.get("observations") != ["result", "exception"]
        or any(
            claim.get(k)
            for k in (
                "models",
                "namedModels",
                "observedInitializers",
                "boundEnvironment",
                "assumptions",
                "allowedChange",
                "contracts",
                "plan",
                "throws",
                "nullable",
                "mayAlias",
            )
        )
        or plan.checkedLemmas
    ):
        raise ValueError("this specialization requires an ordinary strict result == 1 property")
    (rev,) = plan.revisions
    owner, method, desc = runtime_jar.parse_target(recipe.entry)
    if desc != "(I)I":
        raise ValueError("a single int selector and an int return are required")
    p = prepared[rev]
    where = runtime._preparation_dir(p)
    built = {rev: (where, p, runtime._checked(where, p))}
    invocation = recipe.bind(plan, exe, built, "native-selectors", seconds)
    cp_info = invocation.classpaths[rev]
    cp = [where / x["path"] for x in cp_info]
    data = runtime.bound_class(where, p, cp_info[0]["path"], owner)
    if not data or not runtime_jar.method_flags(data, method, desc) & 8:
        raise ValueError("the selected entry is not the prepared static method")
    if any(runtime_jar.read_class(j, PACKAGE + "/Calls") is not None for j in cp):
        raise ValueError("the added call-site class would shadow an existing class")
    [parameter], _ = runtime_jar.parameter_names(data, method, desc)
    low, high = finite_check.envelope(claim["assume"], parameter, max_cases)
    jdk = runtime._verifier_jdk(plan, prepared)
    home = Path(jdk["home"])
    # The class file the checker itself binds for the entry must be the prepared one (class_binding.py): asked once
    # for the task, under the environment every case of it runs in, whatever the number of selectors.
    answer, _ = class_binding.ask(exe, runtime._verifier_env(jdk), where, {
        rev: {"classpath": [str(x) for x in cp], "classes": [{"class": owner, "method": method, "descriptor": desc}]}})
    differs = class_binding.disagreement(owner, answer[rev]["bindings"][0], str(cp[0]), hashlib.sha256(data).hexdigest())
    if differs:
        raise ValueError("the checker binds another class file than the prepared entry: " + differs)
    bindings = workflow_ingest.bound_revisions(plan, prepared)
    if "controls" not in shared:
        shared["controls"] = runtime.run_controls(plan, prepared, work / "controls")
    controls = shared["controls"]
    if isinstance(controls, interfaces.Unsupported) or any(
        workflow_ingest.record_problem(r, bindings) for r in controls
    ):
        raise ValueError("the original JVM controls do not match the selected bytes")
    correspondence, problem = (
        qualification.correspondence(plan, prepared, controls) if claim.get("adapter") else ([], None)
    )
    if problem:
        raise ValueError(str(problem))
    task_dir = out / "tasks" / plan.task
    key = workflow.canonical_digest(
        {"entry": recipe.entry, "classpath": cp_info, "bounds": claim["bounds"], "envelope": [low, high]}
    )
    shared_dir = out / "calls" / key[:20]
    start = time.monotonic()
    cases = shared["calls"].setdefault(key, {})
    reused_values = set(cases)
    admitted, gate, file, batch_cost = selector_batch(
        exe, jdk, cp, owner, method, parameter, claim["assume"], low, high, claim["bounds"], seconds,
        work / "specializations" / plan.task, task_dir, shared_dir, cases, workers)
    order = list(admitted)
    for reference in reversed(finite_check.evidence(Path(plan.folder), plan)):
        if reference.get("status") == "refuted":
            replay = read(Path(plan.folder) / reference["receipt"]).get("replay") or {}
            inputs = replay.get("inputs") or []
            if len(inputs) == 1 and inputs[0]["value"] in order:
                v = inputs[0]["value"]
                order.remove(v)
                order.insert(0, v)
            break
    if first in order:
        order.remove(first)
        order.insert(0, first)
    record = {
        "schema": "native-selector-proof/v1",
        "identity": finite_check.claim_identity(plan),
        "task": plan.task,
        "revision": rev,
        "entry": recipe.entry,
        "guard": claim["assume"],
        "parameter": parameter,
        "assertion": claim["assert"],
        "bounds": claim["bounds"],
        "envelope": [low, high],
        "maxCases": max_cases,
        "admitted": admitted,
        "JDK": jdk["release"],
        "checker": {**runtime._verifier_build(exe), "sha256": runtime.sha256(exe)},
        "classpath": cp_info,
        "correspondence": correspondence,
        "ruleSha256": runtime.sha256(Path(__file__)),
        "emitter": "jvmcontract-batch-result/v1",
        "batch": batch_cost,
        # The rule now reads a row through the shared reader, so a new record names both files it was decided by;
        # `ruleSha256` keeps its meaning, this file's digest, for records from before.
        "ruleFiles": rule_files(),
        "admissionClass": str(gate.relative_to(out)),
        "admissionSha256": runtime.sha256(gate),
        "callsClass": str(file.relative_to(out)),
        "callsSha256": runtime.sha256(file),
        "checked": [],
        "status": "open",
    }
    replay_seconds = 0.0
    for v in order:
        dest = shared_dir / "cases" / case_name(v)
        reused = v in reused_values
        verified = {**cases[v], "raw": str((dest / "native.json").relative_to(out)), "reusedInBatch": reused}
        record["checked"].append(verified)
        if verified["status"] in ("refuted", "needs-jvm-replay"):
            inputs = [{"name": parameter, "type": "int", "value": v}]
            replay_start = time.monotonic()
            replay = replay_candidate.check(
                plan, prepared, inputs, work / (plan.task + "-replay"), entry=recipe.entry
            )
            replay_seconds = time.monotonic() - replay_start
            record["originalJVMReplay"] = replay
            if replay.get("reproduced"):
                record["status"] = "refuted"
            else:
                record["firstBlocker"] = (
                    replay.get("reason") or "the original JVM disagrees with the native case"
                )
            break
        if verified["status"] != "established":
            record["firstBlocker"] = verified["firstBlocker"]
            break
    else:
        record["status"] = "established"
    record["wallSeconds"] = round(time.monotonic() - start, 5)
    record["cost"] = {
        "preparationAndCorrespondenceSeconds": round(start - task_start, 5),
        "checkerWallSeconds": batch_cost["wall"],
        "originalWitnessReplaySeconds": round(replay_seconds, 5),
        "endToEndSeconds": round(time.monotonic() - task_start, 5),
        "peakNativeRssBytes": batch_cost["peakRssBytes"],
    }
    executions.save(task_dir / "result.json", record)
    print(
        f"{plan.task} {record['status']}, {len(record['checked'])}/{len(admitted)} admitted selectors",
        flush=True,
    )
    return record["status"] == plan.expected


def archived_bytes(out, name):
    path = out / name
    if not path.is_file() and path.suffix == ".class":
        path = path.parent.parent / (path.stem + ".jvm-bytecode")
    return workflow.inside(out, path.relative_to(out))


def validate_result(folder, plan, path):
    doc = read(path)
    if (
        doc["identity"] != finite_check.claim_identity(plan)
        or doc["task"] != plan.task
        or [doc["revision"]] != list(plan.revisions)
        or not doc["classpath"]
    ):
        raise ValueError("different frozen inputs")
    out = path.parents[2]
    calls = archived_bytes(out, doc["callsClass"])
    gate = archived_bytes(out, doc["admissionClass"])
    if runtime.sha256(calls) != doc["callsSha256"] or runtime.sha256(gate) != doc["admissionSha256"]:
        raise ValueError("different specialization bytecode")
    entry = recipes.translate(plan).entry
    if (
        doc["entry"] != entry
        or doc["guard"] != plan.claim["assume"]
        or doc["assertion"] != plan.claim["assert"]
        or doc["bounds"] != plan.claim["bounds"]
    ):
        raise ValueError("different statement")
    parameter = doc.get("parameter", "code")
    low, high = finite_check.envelope(doc["guard"], parameter, doc.get("maxCases", finite_check.LIMIT))
    if doc["envelope"] != [low, high]:
        raise ValueError("different proved envelope")
    if doc.get("emitter") != "jvmcontract-batch-result/v1":
        source = workflow.inside(out, (path.parent / "Admission.java").relative_to(out))
        if source.read_text() != java_source(
            "Admission", admission_methods(plan.claim["assume"], parameter, low, high)
        ):
            raise ValueError("the compiled admission source differs from the frozen full guard")
    else:
        digest = hashlib.sha256(f'{parameter}\n{doc["guard"]}'.encode()).hexdigest()
        if runtime_jar.source_file(gate.read_bytes()) != "guard-" + digest:
            raise ValueError("different selector admission guard")
    bytecode_selectors(calls.read_bytes(), "Calls", low, high, runtime_jar.parse_target(entry))
    admitted = bytecode_selectors(gate.read_bytes(), "Admission", low, high)
    checked = doc["checked"]
    ids = [r["selector"] for r in checked]
    if (
        not admitted
        or admitted != doc["admitted"]
        or not set(ids) <= set(admitted)
        or len(set(ids)) != len(ids)
    ):
        raise ValueError("inconsistent admitted cases")
    for r in checked:
        raw = case_pack.read(out, r["raw"])  # the file, or its member of the pack its cases are kept in
        if hashlib.sha256(raw).hexdigest() != r["rawSha256"]:
            raise ValueError("different raw checker output")
        if r["status"] != "open":
            decoded = checker_output.wire.decode(raw.decode(errors="replace"), "prove")
            if not decoded.ok or len(decoded.outcomes) != 1:
                raise ValueError(decoded.reason or "the retained checker record is not one outcome")
            (answer,) = decoded.outcomes
            name = PACKAGE + ".Calls#" + case_name(r["selector"]) + "()"
            if (
                r["target"] != name
                or disposition(answer, name, doc["bounds"], r["exit"])[0] != r["status"]
                or r.get("assumptions", []) != (answer.get("stated") or {}).get("assumptions", [])
            ):
                raise ValueError("native status does not follow from the retained checker record")
    status = doc["status"]
    if status not in {"established", "refuted", "open"}:
        raise ValueError("unknown native selector disposition")
    if status == "established" and (
        set(ids) != set(admitted) or any(r["status"] != "established" for r in checked)
    ):
        raise ValueError("incomplete native coverage")
    if status == "refuted":
        replay = doc.get("originalJVMReplay", {})
        if (
            not checked
            or checked[-1]["status"] not in ("refuted", "needs-jvm-replay")
            or not replay.get("reproduced")
            or replay.get("entry") != entry
        ):
            raise ValueError("the violation lacks an original JVM replay")
        side = replay["sides"][doc["revision"]]
        inputs = [{"name": parameter, "type": "int", "value": checked[-1]["selector"]}]
        if (
            replay.get("claimKey") != plan.claim["key"]
            or replay.get("jdkRelease") != doc["JDK"]
            or not side.get("admitted")
            or side.get("satisfies") is not False
            or side["classpath"] != [x["sha256"] for x in doc["classpath"]]
            or replay["inputs"] != inputs
            or side.get("program") != replay_candidate.source(entry, plan.claim, inputs, [parameter])
        ):
            raise ValueError("different replay binding or input")
    return {
        "status": status,
        "record": os.path.relpath(path, folder),
        "admitted": len(admitted),
        "checked": len(ids),
        "firstBlocker": doc.get("firstBlocker"),
    }


def evidence_roots(folder):
    from targets.claim_history import evidence_folders

    folder = Path(folder).resolve()
    return [
        (directory, manifest)
        for directory, manifest in evidence_folders(folder.parent.parent, folder)
        if (directory / "records/native-selectors").is_dir()
    ]


def evidence(folder, plan, roots=None):
    from targets.claim_history import has_evidence

    folder = Path(folder).resolve()
    accepted = []
    seen = set()
    for directory, manifest in evidence_roots(folder) if roots is None else roots:
        for path in sorted(
            (directory / "records/native-selectors").glob(f"*/*/tasks/{plan.task}/result.json")
        ):
            if not has_evidence(directory, manifest, folder.relative_to(folder.parent.parent), path):
                continue
            signature = (path.parents[2].name, runtime.sha256(path))
            if signature in seen:
                continue
            seen.add(signature)
            try:
                accepted.append(validate_result(folder, plan, path))
            except (OSError, IndexError, ValueError, KeyError, TypeError, struct.error) as exc:
                accepted.append(
                    {
                        "status": "ineligible",
                        "record": os.path.relpath(path, folder),
                        "firstBlocker": str(exc),
                    }
                )
    return sorted(accepted, key=lambda record: Path(record["record"]).parents[2].name)


def _default_batch_jobs():
    raw = (os.environ.get("VERIFY_CPUS") or "").strip()
    try:
        return max(1, min(64, int(float(raw)))) if raw else 1
    except ValueError:
        return 1


def main(argv):
    import build

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("example")
    parser.add_argument("tasks")
    parser.add_argument("--checker-seconds", type=int, default=90)
    parser.add_argument("--first", type=int, help="check this selector first when the full guard admits it")
    parser.add_argument("--max-cases", type=int, default=finite_check.LIMIT)
    parser.add_argument("--batch-jobs", type=int, default=_default_batch_jobs())
    a = parser.parse_args(argv)
    (folder,) = build.EXAMPLES.glob(a.example + "-*")
    example = build.load_example(folder)
    target = sidecar.load(folder, example)
    try:
        names = a.tasks.split(",")
        plans = [route.resolve(folder, example, target, t) for t in names]
        if (
            len(names) != len(set(names))
            or any(not isinstance(p, interfaces.TaskPlan) or len(p.revisions) != 1 for p in plans)
            or len({tuple(p.revisions) for p in plans}) != 1
            or a.checker_seconds <= 0
            or not 1 <= a.max_cases <= 65534
        ):
            raise ValueError("select distinct tasks on one original revision")
        exe = runtime.jvmcontract()
        if not exe:
            raise ValueError("no built native checker")
        exe = str(Path(exe).resolve())
        (rev,) = plans[0].revisions
        out = folder / "records/native-selectors" / rev / executions.new_id(executions.now())
        out.mkdir(parents=True)
        with tempfile.TemporaryDirectory(prefix="native-selectors-") as tmp:
            work = Path(tmp)
            shared = {"prepared": {}, "calls": {}}
            passed = True
            for plan in plans:
                task_start = time.monotonic()
                p = route.prepare_revision(plan, rev, work / "prepare" / plan.task, shared["prepared"])
                if isinstance(p, interfaces.Unsupported) or p.stage != "artifacts-ready":
                    raise ValueError("preparation failed for " + rev)
                passed = (
                    check(
                        plan,
                        {rev: p},
                        shared,
                        work,
                        out,
                        exe,
                        a.checker_seconds,
                        a.first,
                        a.max_cases,
                        task_start,
                        a.batch_jobs,
                    )
                    and passed
                )
            try:  # the run's per-case output, one file a folder from here on: the validator reads it there
                case_pack.pack(out)
            except (OSError, ValueError, SystemExit) as exc:
                print(f"the per-case output was left loose ({exc}): python3 examples/tools/targets/case_pack.py "
                      f"pack {a.example} before a commit", file=sys.stderr)
            return 0 if passed else 1
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, RuntimeError) as exc:
        parser.exit(1, f"native selector checks unresolved: {exc}\n")
