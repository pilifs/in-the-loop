"""Repeat the original numbered concurrency checks in a job and retain each fresh result."""

import argparse
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BUILD = ROOT / "examples/tools/build.py"
CAMPAIGN = ROOT / "verification/next-proof-campaign-results.json"
sys.path.insert(0, str(ROOT / "llm-dlc/tools"))


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(number, *args):
    subprocess.run([sys.executable, str(BUILD), number, *args], cwd=ROOT, check=True)


def monitor_claim(task, record, modes):
    property_ = task.split("-")[0]
    rows = [(mode, row) for mode in modes for row in record["explorations"][mode]["completed"]]
    if not rows or any(not record["explorations"][mode]["completed"] for mode in modes):
        raise ValueError(f"{task} lacks a completed invocation order")
    if property_ == "size":
        decisions = [sum(owner != 0 for owner in row["field"]) == (2 if mode.startswith("distinct-") else 1)
                     for mode, row in rows]
    elif property_ == "distinct":
        decisions = [row["returns"] == [1, 1] and row["field"] == [1, 2] for _, row in rows]
    elif property_ in {"history", "histories", "serial"}:
        decisions = [row["linearizable"] for _, row in rows]
    else:
        raise ValueError(f"unregistered monitor property {task}")
    return {"status": "established" if all(decisions) else "refuted", "histories": len(rows),
            "violations": decisions.count(False), "modes": modes}


def recheck_frontier(number, contract, receipt, out):
    packet = read(receipt)
    command(number, "--monitor-histories", contract["id"], "--check-frontier", str(receipt))
    if contract["id"] != "tickets-method":
        return
    graphs = json.loads(gzip.decompress((receipt.parent / "frontier.json.gz").read_bytes()))
    rows = graphs["modes"]["overlap"]["nodes"]
    node, row = next((i, r) for i, r in enumerate(rows) if r[1] >= 0 and r[2] >= 0)
    row[2] = -1
    with tempfile.TemporaryDirectory() as td:
        changed = Path(td) / "result.json"
        compressed = changed.parent / "frontier.json.gz"
        compressed.write_bytes(gzip.compress(json.dumps(graphs).encode(), mtime=0))
        packet["frontier"]["sha256"] = digest(compressed)
        changed.write_text(json.dumps(packet))
        cmd = [sys.executable, str(BUILD), number, "--monitor-histories", contract["id"], "--check-frontier", str(changed)]
        failed = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
        expected = f"missing enabled successor at state {node} for worker-1"
        if failed.returncode != 1 or expected not in failed.stderr:
            raise ValueError(f"removed enabled edge did not reach its coverage check: {failed.stderr}")
        diagnostic = next(line for line in failed.stderr.splitlines() if expected in line)
    (out / "missing-successor.json").write_text(json.dumps(
        {"contract": contract["id"], "mode": "overlap", "node": node, "actor": "worker-1",
         "fault": "remove an enabled edge and rehash the certificate", "refused": diagnostic}, indent=2) + "\n")


def rerun(number, folder, target, prior, out, trial):
    decisions = {}
    numbered = []
    if number in {"342", "343"}:
        for contract in target["monitorContracts"]:
            records = folder / "records/monitor-histories" / contract["id"]
            before = {p: digest(p) for p in records.glob("*/result.json")}
            command(number, "--monitor-histories", contract["id"])
            fresh = [p for p in records.glob("*/result.json") if before.get(p) != digest(p)]
            if len(fresh) != 1:
                raise ValueError(f"{contract['id']} produced {len(fresh)} new receipts")
            packet = read(fresh[0])
            if trial.startswith("qualified"):
                recheck_frontier(number, contract, fresh[0], out)
                numbered.extend((fresh[0], fresh[0].parent / "frontier.json.gz"))
            else:
                shutil.copyfile(fresh[0], out / (contract["id"] + ".json"))
            if packet["status"] != contract["expected"] or packet["entry"] != contract["entry"]:
                raise ValueError(f"{contract['id']} changed its subject or conclusion")
            for claim in prior["claims"]:
                if claim["revisions"] == [contract["revision"]]:
                    modes = claim["compiledScheduleProperty"]["modes"]
                    decisions[claim["task"]] = monitor_claim(claim["task"], packet, modes)
    else:
        for workers in (2, 3):
            path = folder / f"records/schedule-reduction/{workers}-workers.json"
            before = digest(path)
            command(number, "--schedule-reduction", "--workers", str(workers))
            if before == digest(path):
                raise ValueError(f"no fresh {workers}-worker result")
            packet = read(path)
            if (not packet["exactOutcomeAgreement"] or len(packet["cases"]) != (12 if workers == 2 else 3)
                    or packet["JVMHistoriesMatched"] != (36 if workers == 2 else 0)):
                raise ValueError(f"incomplete {workers}-worker schedule corpus")
            if trial.startswith("qualified"):
                archived = [p for p in path.with_suffix("").glob("*/result.json") if digest(p) == digest(path)]
                if len(archived) != 1:
                    raise ValueError("the new seat measurement has no unique immutable numbered receipt")
                numbered.append(archived[0])
            else:
                shutil.copyfile(path, out / path.name)
        decisions["owners-identity"] = {"status": "established", "twoWorkerJVMHistories": 36,
                                         "threeWorkerJVMHistories": 0}
        witness = next(c["JVMWitnessReplays"][0] for c in prior["claims"] if c["task"] == "owners-named")
        archived = ROOT / witness["file"]
        if digest(archived) != witness["sha256"]:
            raise ValueError("the archived JVM witness changed")
        with tempfile.TemporaryDirectory() as tmp:
            inputs = Path(tmp) / "inputs.json"
            inputs.write_text(json.dumps({"inputs": read(archived)["inputs"]}))
            args = [sys.executable, str(BUILD), number, "--task", "owners-named", "--replay-witness", str(inputs)]
            replay = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, check=True)
            reviewed = json.loads(replay.stdout)
        packet = folder / reviewed["path"]
        result = read(packet)
        shutil.copyfile(packet, out / "owners-named.json")
        if (reviewed["status"] != "witness-reproduced" or result.get("reproduced") is not True
                or result["observations"] != ["result", "exception"]
                or result["inputs"] != read(archived)["inputs"] or result["sides"]["named"]["values"] != [0, None]):
            raise ValueError("the original JVM did not reproduce the named-seat control")
        decisions["owners-named"] = {"status": "refuted", "method": "original JVM replay"}
    actual = {k: v["status"] for k, v in decisions.items()}
    expected = {c["task"]: c["expected"] for c in prior["claims"]}
    if actual != expected:
        raise ValueError(f"changed commissioning outcomes: {actual}, registered {expected}")
    return decisions, numbered


def verified_collection(record):
    """Reopen one original collector and each file its output inventory names."""
    result_file = ROOT / record["receipt"]
    raw = gzip.decompress((ROOT / record["archivedReceipt"]).read_bytes())
    if hashlib.sha256(raw).hexdigest() != record["receiptSha256"]:
        raise ValueError(f"{record['job']} collector receipt differs")
    if result_file.is_file() and result_file.read_bytes() != raw:
        raise ValueError(f"{record['job']} archived and published receipts disagree")
    result = json.loads(raw)
    inventory = {item["path"]: item["sha256"] for item in result["outputs"]}
    if ((result["id"], result["status"], result["sourceCommit"]) !=
            (record["job"], record["status"], record["source"]) or inventory != record["outputs"]):
        raise ValueError(f"{record['job']} job or output inventory differs")
    files = {}
    for name, expected in inventory.items():
        path = ROOT / record.get("retained", {}).get(name, name)
        if digest(path) != expected:
            raise ValueError(f"{name} differs from its collector")
        files[name] = path
    return result, files


def read_results():
    """Read the immutable receipt index and reproduce the counts without launching a checker."""
    records = read(HERE / "commissioning-receipts.json")["jobs"]
    batches = {}
    for record in records:
        result, files = verified_collection(record)
        inventory = record["outputs"]
        row = {"status": result["status"], "job": result["id"], "stepSeconds": result["steps"][0]["wallSeconds"]}
        batches.setdefault(record["batch"], {})[record["example"]] = row
        if result["status"] != "passed":
            row["firstFailure"] = record["firstFailure"]
            continue
        summary, = (read(path) for path in files.values() if path.name == "summary.json")
        for name, expected in summary.get("numberedReceipts", {}).items():
            if inventory.get(name) != expected:
                raise ValueError(f"{name} was not collected on this attempt")
        row["claims"] = {k: v["status"] for k, v in summary["claims"].items()}
        if record["example"] in ("342", "343") and summary.get("numberedReceipts"):
            counts = [v for p in files.values() if p.name == "result.json"
                      for v in read(p)["frontier"]["checked"].values()]
            row.update(modes=len(counts), states=sum(v["states"] for v in counts),
                       enabledTransitions=sum(v["enabledTransitions"] for v in counts))
        if record["example"] == "344" and summary.get("numberedReceipts"):
            two, = (read(p) for p in files.values() if p.name == "result.json" and "2-workers" in p.parts)
            case, = (c for c in two["cases"] if c["shape"] == "shared-log" and c["calls"] == [2, 2])
            row["sharedLogTwoCallsEach"] = case["measurements"]
            row["byNameMissing"] = case["byNameMissing"]
    return batches


def value_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def sealed_round(number, seal):
    """A round's report, checked against its declared plan and its seal as rounds.py wrote them (retired 2026-12-22)."""
    folder = ROOT / "llm-dlc/loops/rounds/in-the-loop-concurrency-proof-library" / number
    report = read(folder / "results" / (seal + ".json"))
    plan = read(folder / "declaration.json")
    outcomes = {m["slot"]: m["outcome"] for m in report["members"]}
    slots = [m["slot"] for p in plan["positions"] for m in p["members"]]
    rows = [[s, *(outcomes.get(s, {}).get(k) for k in ("state", "evidence", "why"))] for s in slots]
    if (slots != [m["slot"] for m in report["members"]]
            or plan["planSha256"] != report["planSha256"] or report["round"] != number
            or value_digest({k: v for k, v in plan.items() if k != "planSha256"}) != plan["planSha256"]
            or value_digest({"planSha256": plan["planSha256"], "outcomes": rows}) != seal or report["sealSha256"] != seal):
        raise ValueError(f"round {number} differs from the declared plan and sealed outcomes")
    return report


def first_reactor_handoff(report, member):
    """A later landing replaced the handoff at the same path. The round saw these bytes."""
    from project_assessment import original_bytes

    raw = original_bytes(ROOT, report["line"], Path(member["case"]) / "handoff.json")
    sha = hashlib.sha256(raw).hexdigest()
    if sha != read(HERE / "round-3/reactor-setup.json")["firstHandoffSha256"]:
        raise ValueError("the original Reactor handoff differs from the one the round saw")
    return json.loads(raw), sha


def read_round_two():
    """Reopen the sealed transfer, both numbered attempts and the setup that stopped before execution."""
    seal = "4c72542080ba9d42c719001c4cac47bf5d72e964a349cec02c6b162d50361512"
    report = sealed_round("2", seal)
    jackson, reactor = report["members"]
    evidence = jackson["outcome"]["evidence"]
    review_file = ROOT / evidence["review"]
    if digest(review_file) != evidence["reviewSha256"]:
        raise ValueError("the landed Jackson review differs from its seal")
    review = read(review_file)
    attempts = []
    for job in review["attempts"]:
        result = ROOT / "verification/results/2026/12/06" / job["job"] / "result.json"
        if digest(result) != job["receiptSha256"]:
            raise ValueError(f"{job['job']}: collector differs from the landed review")
        collected = read(result)
        for item in collected["outputs"]:
            if digest(ROOT / item["path"]) != item["sha256"]:
                raise ValueError(f"{item['path']} differs from the original collector")
        attempts.append({"job": job["job"], "status": collected["status"], "outputs": len(collected["outputs"])})
    claims = {c["id"]: c for c in review["claims"]}
    formal = claims["q7"]["sides"]["fix"]
    numbered = read(review_file.parent / formal["receipt"])
    bindings = read(review_file.parent / "runs" / attempts[-1]["job"] / "site-bindings.json")
    first, = (review_file.parent / "runs" / attempts[0]["job"]).glob("receipts/q7-fix/executions/*/attempt.json")
    handoff, _ = first_reactor_handoff(report, reactor)
    gate = handoff["roleAdmission"]
    if gate["eligible"] or gate["roleStops"].get("observation") != reactor["outcome"]["why"]:
        raise ValueError("the sealed Reactor handoff no longer reproduces its recorded stop")
    return {"seal": seal, "jobs": attempts, "firstNumberedStop": read(first)["refusal"],
            "serial": {k: {side: v["observation"] for side, v in c["sides"].items()}
                       for k, c in claims.items() if c.get("paired", {}).get("status") == "established"},
            "strict": {**{k: formal[k] for k in ("checkedEntry", "engine", "assume", "assert", "bounds", "jdk")},
                       "status": numbered["conclusion"]["status"], "vacuous": numbered["conclusion"]["vacuous"]},
            "jvmSlot": bindings["jvmReadback"], "reactor": {"eligible": gate["eligible"], "blocked": gate["blocked"]}}


def reactor_setup():
    """Recompose the launch environment in memory from the original setup jobs."""
    sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
    import project_environment
    import project_evidence

    receipt = sealed_round("2", "4c72542080ba9d42c719001c4cac47bf5d72e964a349cec02c6b162d50361512")
    member, = (m for m in receipt["members"] if m["position"] == "reactor-current-connection")
    case = ROOT / member["case"]
    pair, plan = read(case / "comparison.json"), read(case / "plan.json")
    first, first_sha = first_reactor_handoff(receipt, member)
    bound = project_evidence.handoff(ROOT, pair, project_evidence.job_setup.queue_view())
    gate = project_environment.admission(ROOT, pair, plan, bound)
    if (gate["blocked"] or gate["eligible"] != [q["id"] for q in plan["claims"]]
            or bound["lockSha256"] != first["lockSha256"] or bound["buildJdk"] != first["jdk"]):
        raise ValueError("the registered roles did not resolve on the original setup")
    return {"roundSeal": receipt["sealSha256"], "slot": member["slot"], "revisions": bound["revisions"],
            "firstHandoffSha256": first_sha, "firstStop": member["outcome"]["why"],
            "inputLockSha256": bound["lockSha256"], "buildJdk": bound["buildJdk"], "launcher": bound["jdk"],
            "eligible": gate["eligible"], "roles": gate["prepared"],
            "scope": "Environment admission on the original receipts. The project caller and checker have not run."}


def read_permission():
    """Validate the collector and independently check the published model graph without starting TLC."""
    sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "examples/tools")]
    import project_protocol

    job, outputs = verified_collection(read(HERE / "round-3/permission-job.json"))
    folder = ROOT / "examples/650-reference-array-atomics/protocol"
    registration = folder / "protocol-question.json"
    req = read(registration)
    by_name = {p.name: p for p in outputs.values()}
    summary = read(by_name["result.json"])
    invoked = f"python3 {(folder / 'trial.py').relative_to(ROOT)} --run {digest(registration)}"
    if ([step["run"] for step in job["job"]["spec"]["steps"]] != [invoked]
            or summary["job"] != job["id"] or summary["registrationSha256"] != digest(registration)
            or summary["arguments"] != project_protocol.configuration(req, (folder / req["config"]).read_text())
            or any(summary[k] != req[k] for k in ("assessment", "url", "toolSha256", "jdkReleaseSha256"))
            or not all(original_input(name, sha, job["sourceCommit"]) for name, sha in req["inputs"].items())):
        raise ValueError("the registered model, toolchain or recorded job differs")
    exploration = project_protocol.exploration(req, by_name["tlc-output.txt"].read_text(), by_name["states.txt"].read_text(),
                                               summary["exitCode"])
    controls = read(by_name["controls.json"])
    if exploration != summary["exploration"] or exploration != controls["exploration"]:
        raise ValueError("the independent successor cover differs from the original collector")
    return {"job": job["id"], "status": job["status"], "seconds": job["steps"][0]["wallSeconds"],
            "peakBytes": job["usage"]["peakMemoryBytes"], **controls}


def original_input(name, expected, commit):
    """An export can supply the pinned bytes. A checkout can also recover a superseded input at its source."""
    path = ROOT / name
    if path.is_file() and digest(path) == expected:
        return True
    from project_assessment import original_bytes

    return hashlib.sha256(original_bytes(ROOT, commit, Path(name))).hexdigest() == expected


def exchange_fixture(destination, *, replay):
    """Commission the compiled mailbox frame interval or recheck its retained class and JVM outputs."""
    sys.path[:0] = [str(ROOT / "llm-dlc/tools"), str(ROOT / "examples/tools"), str(ROOT / "jobs")]
    import case_helpers
    import immutable
    from targets import frame_transfer

    first = read(HERE / "round-5/exchange-first.json")
    inputs = {}
    for key in ("registration", "toolchainRegistration"):
        record = first[key]
        path = ROOT / record["path"]
        if digest(path) != record["sha256"]:
            raise ValueError("changed fixture registration: " + record["path"])
        inputs[key] = read(path)
    spec = inputs["registration"]
    folder = (ROOT / first["registration"]["path"]).parent
    java = folder / spec["fixture"]
    if digest(java) != spec["sourceSha256"]:
        raise ValueError("the fixture source differs from its registration")
    roles = {key: inputs["toolchainRegistration"][key] for key in ("compileJdk", "jdk")}
    class_file = destination / "ExchangeMailbox.class.gz"
    stdout = destination / "jvm.txt"
    if replay:
        data = gzip.decompress(class_file.read_bytes())
        observed = stdout.read_bytes()
    else:
        from targets import memory_order, runtime_jdk
        compiler = Path(runtime_jdk.build_home())
        observer = Path(runtime_jdk.home(21))
        if roles != {"compileJdk": memory_order.jdk_identity(compiler), "jdk": memory_order.jdk_identity(observer)}:
            raise ValueError("the fixture compiler or observation JVM differs from its pinned role")
        with tempfile.TemporaryDirectory() as work:
            subprocess.run([str(compiler / "bin/javac"), "-g:none", "--release", "21", "-d", work, str(java)], check=True)
            data = (Path(work) / "ExchangeMailbox.class").read_bytes()
            observed = subprocess.check_output([str(observer / "bin/java"), "-cp", work, "ExchangeMailbox"])
    class_sha = hashlib.sha256(data).hexdigest()
    if (class_sha != first["java"]["compiledClassSha256"]
            or observed.decode().splitlines() != ["class=" + class_sha, *spec["serialRows"], spec["castFailure"]]):
        raise ValueError("the loaded class, serial controls or exceptional JVM update differs")
    oracle = case_helpers.load(folder / "exchange_oracle.py")
    verified = oracle.check(data, spec)
    result = {"registrationSha256": first["registration"]["sha256"], "classSha256": class_sha,
              "sharedSemanticsSha256": digest(Path(frame_transfer.__file__)), "oracleSha256": digest(folder / "exchange_oracle.py"),
              "jdkRoles": roles, "jvmSha256": hashlib.sha256(observed).hexdigest(), "castControl": spec["castFailure"],
              **verified}
    raw = immutable.encoded(result)
    receipt = destination / "result.json"
    if replay:
        if receipt.read_bytes() != raw:
            raise ValueError("the rebuilt prefix checks differ from the recorded result")
    else:
        immutable.publish(class_file, gzip.compress(data, mtime=0))
        immutable.publish(stdout, observed)
        immutable.publish(receipt, raw)
    cases = result["cases"]
    return {"classSha256": class_sha, "cases": len(cases), "serialRows": len(verified["serialRows"]),
            **{key: sum(row[key] for row in cases) for key in ("completeOrders", "prefixes", "edges")},
            "negativeControls": sum(len(row["rejectedControls"]) for row in cases), "castControl": spec["castFailure"]}


def read_exchange():
    receipt, files = verified_collection(read(HERE / "round-5/exchange-job.json"))
    folder = ROOT / "examples/650-reference-array-atomics/records/exchange-frames" / receipt["id"]
    expected = {folder / name for name in ("result.json", "ExchangeMailbox.class.gz", "jvm.txt")}
    if (set(files.values()) != expected or receipt["status"] != "passed" or receipt["fulfillment"]["state"] != "fulfilled"
            or [step["status"] for step in receipt["steps"]] != ["passed", "passed"]):
        raise ValueError("the mailbox run lacks a complete commissioning and replay")
    return {"job": receipt["id"], "source": receipt["sourceCommit"], "outputs": len(files),
            "usage": receipt["usage"], **exchange_fixture(folder, replay=True)}


def read_compiled_fixture(index, record_dir, evidence_files, checker):
    """Authenticate both collector steps and the full retained evidence set before invoking its replay."""
    receipt, files = verified_collection(read(HERE / index))
    example = ROOT / "examples/650-reference-array-atomics"
    folder = example / "records" / record_dir / receipt["id"]
    script = example / "controls" / checker
    output = str(folder.parent.relative_to(ROOT) / "$VERIFY_JOB_ID")
    command = ["python3", str(script.relative_to(ROOT))]
    steps = [shlex.split(s["run"]) for s in receipt["job"]["spec"]["steps"] if s.get("phase") == "proof"]
    if (set(files.values()) != {folder / n for n in (*evidence_files, "result.json")}
            or receipt["status"] != "passed" or receipt["fulfillment"]["state"] != "fulfilled"
            or [s["status"] for s in receipt["steps"]] != ["passed", "passed"]
            or steps != [[*command, output], [*command, "--replay", output]]):
        raise ValueError("the compiled fixture needs its registered proof and retained-evidence replay steps")
    sys.path.insert(0, str(ROOT / "llm-dlc/tools"))
    import case_helpers

    return {"job": receipt["id"], "source": receipt["sourceCommit"], "outputs": len(files),
            "usage": receipt["usage"], **case_helpers.load(script).run(folder, replay=True)}


def read_guarded_delivery():
    return read_compiled_fixture("round-6/callback-job.json", "guarded-delivery", ("classes.zip", "jvm.txt"), "check_guarded_delivery.py")


def read_exchange_entry():
    return read_compiled_fixture("round-7/entry-job.json", "exchange-entry", ("ExchangeEntry.class.gz", "jvm.txt"), "check_exchange_entry.py")


def read_mailbox_history():
    """Authenticate and reproduce the cyclic mailbox graph from the two original commissioning receipts."""
    result = read_compiled_fixture("round-8/mailbox-job.json", "mailbox-history", ("reachable.json.gz",), "check_mailbox_history.py")
    graph = ROOT / "examples/650-reference-array-atomics/records/mailbox-history" / result["job"] / "reachable.json.gz"
    rows = json.loads(gzip.decompress(graph.read_bytes()))
    idle = ["idle", 0]
    initial, = (i for i, (s, _) in enumerate(rows) if s == [0, idle, idle, False, 0])

    def walk(node, actor, *choices):
        path = [node]
        for choice in choices:
            node, = (target for who, move, target, _ in rows[node][1] if who == actor and move == choice)
            path.append(node)
        return path

    cycle = walk(initial, 0, "offer A", "step", "step", "take", "step", "step", "step", "step")
    if cycle[-1] != initial:
        raise ValueError("the retained successful offer and take do not return to the same invocation boundary")

    _, fixture = verified_collection(read(HERE / "round-5/exchange-job.json"))
    jvm, = (p for p in fixture.values() if p.name == "jvm.txt")
    measured = jvm.read_text().splitlines()[1:-1]

    def serial(releaser):
        observations = []
        names = {0: "-", 1: "A", 2: "B"}
        offering = 1 - releaser
        for occupied in (False, True):
            start = walk(initial, 0, "offer A", "step", "step")[-1] if occupied else initial
            for pool in ("A", "B"):
                for offer_first in (False, True):
                    node = start
                    for actor in ((offering, releaser) if offer_first else (releaser, offering)):
                        if actor == releaser:
                            path = walk(node, actor, "take", "step", "step", "step", "step")
                            site, returned = rows[path[-2]][0][actor+1]
                            if site != "reference-return":
                                raise ValueError("missing original areturn on the serial path")
                        else:
                            path = walk(node, actor, "offer " + pool, "step", "step")
                            site, accepted = rows[path[-2]][0][actor+1]
                            if site != "boolean-return":
                                raise ValueError("missing original ireturn on the serial path")
                        node = path[-1]
                    observations.append([str(occupied).lower(), pool, str(offer_first).lower(), names[returned],
                                         str(bool(accepted)).lower(), names[rows[node][0][0]]])
        return observations

    # The last JVM column records unchanged guard elements, which the frame executor checks at each atomic step.
    expected = [line.split() for line in measured]
    if (len(expected) != 8 or any(len(row) != 7 or row[-1] != "true" for row in expected)
            or any(serial(actor) != [row[:-1] for row in expected] for actor in (0, 1))):
        raise ValueError("the cyclic graph's serial returns, offer results or final cell differ from the original JVM")
    witnesses = []
    for select_earlier in (True, False):
        first = walk(initial, 0, "offer A", "select" if select_earlier else "step", "step", "take", "step")[-1]
        for pool, value in (("A", 1), ("B", 2)):
            installed = walk(first, 1, "offer " + pool, "step" if select_earlier else "select", "step")[-1]
            at_return = walk(installed, 0, "step", "step")[-1]
            after_left = walk(at_return, 0, "step")[-1]
            after_right = walk(after_left, 1, "take", "step", "step", "step", "step")[-1]
            cell = value if select_earlier else -value
            if (rows[at_return][0] != [cell, ["reference-return", -1 if select_earlier else 1], idle, True, 0]
                    or rows[after_left][0] != [cell, idle, idle, True, int(select_earlier)]
                    or rows[after_right][0] != [0, idle, idle, True, 1]):
                raise ValueError("the retained old and new return identities disagree at the relink")
            witnesses.append({"reinstalledPool": pool, "selected": "earlier" if select_earlier else "later",
                              "beforeEarlierReturn": at_return, "afterEarlierReturn": after_left,
                              "afterLaterReturn": after_right, "selectedReturnsAfterEach": [rows[i][0][4] for i in (after_left, after_right)]})
    return {**result, "repeatableCycle": cycle, "relinkWitnesses": witnesses, "serialJvmRows": measured}


def sealed_project_attempt(report):
    """Verify every original output and the exact publication named by the round."""
    sys.path.insert(0, str(ROOT / "examples/tools"))
    from project_assessment import original_bytes
    from project_evidence import JobOutput

    member, = report["members"]
    evidence = member["outcome"]["evidence"]
    case = Path(evidence["review"]).parent
    directory = ROOT / case
    frozen = original_bytes(ROOT, evidence["commit"], case / "review.json")
    if (hashlib.sha256(frozen).hexdigest() != evidence["reviewSha256"]
            or frozen != (directory / "review.json").read_bytes()):
        raise ValueError("the sealed first publication differs from the round")
    prior = json.loads(frozen)
    attempt, = prior["attempts"]
    job = attempt["job"]
    collector = JobOutput(ROOT, job)
    if hashlib.sha256(collector.raw).hexdigest() != attempt["receiptSha256"]:
        raise ValueError("the frame collector differs from the sealed attempt")
    for name in collector.outputs:
        collector.output(name)
    return case, prior, collector


def republish_collected(case, collector, additional=()):
    """Rebuild the ordinary JSON, Markdown and subject index on private copies of the inputs."""
    from project_assessment import rollup
    from project_evidence import within
    import project_review

    directory = ROOT / case
    job = collector.receipt["id"]
    pair = read(directory / "comparison.json")
    plan = read(directory / "plan.json")
    handoff = read(directory / "handoff.json")
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        # The writer owns its output paths. Give it private copies of the comparison,
        # input lock, task receipts, registered deployment evidence and the original job.
        paths = [case.parents[1], Path(handoff["lock"]).parent, collector.directory,
                 Path("verification/batches") / (pair["entry"] + "-proof.json")]
        paths += [Path(t["receipt"]) for t in handoff["tasks"]]
        paths += [Path(v["path"]) for v in plan["registration"]["deployment"].values()
                  if isinstance(v, dict) and "path" in v and "sha256" in v]
        for path in [*paths, *additional]:
            source = within(ROOT, str(path))
            dest = scratch / path
            if dest.exists():
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            if source.is_dir():
                shutil.copytree(source, dest)
            else:
                shutil.copyfile(source, dest)
        view = {"jobs": [{"id": job, "state": "collected", "result": {"where": "here"}}]}
        published = project_review.publish(scratch, pair, view)
        if read(scratch / case / "review.json") != published:
            raise ValueError("the written project review differs from its qualified result")
        markdown = (scratch / case / "review.md").read_text()
        summary = rollup(scratch, [{"position": 1, "case": str(case), "url": pair["url"]}])
        return published, markdown, summary


def read_frame_round(number, seal):
    """Rebuild a sealed Jackson review and its subject index without changing the first publication."""
    report = sealed_round(number, seal)
    from project_assessment import original_bytes
    from project_evidence import within

    case, prior, collector = sealed_project_attempt(report)
    evidence = report["members"][0]["outcome"]["evidence"]
    directory = ROOT / case
    attempt, = prior["attempts"]
    job = attempt["job"]
    if number == "4":
        expected = json.loads(original_bytes(ROOT, evidence["commit"], case / "frame-readback.json"))
        first_verdict = "open"
    else:
        expected = prior["conditionalFrameTransfer"]
        first_verdict = "established"
    claim = expected["claim"]
    original = next(q for q in prior["qualifiedQuestions"] if q["id"] == claim)
    if original["verdict"] != first_verdict or expected["job"] != job:
        raise ValueError("the sealed conditional verdict or collector differs")
    plan = read(directory / "plan.json")
    published, markdown, summary = republish_collected(case, collector)
    by_subject = summary["positions"][0]["subjectEvidence"]["subjects"]
    checked = published["conditionalFrameTransfer"]
    qualified = next(q for q in published["qualifiedQuestions"] if q["id"] == claim)
    finite = [q for q in published["qualifiedQuestions"] if q["id"] != claim]
    indexed, = (row for subject in by_subject for row in subject["evidence"] if row["id"] == claim)
    if (checked != expected
            or qualified["verdict"] != "established" or qualified["formal"] or qualified["pairedFormal"]
            or published["pairedProductProofs"] != prior["pairedProductProofs"]
            or any(summary["strictProductProofs"].values()) or indexed["publicEntry"] != checked["publicEntry"]
            or indexed["entryConditions"] != checked["entry"] or indexed["strict"]
            or any(indexed[key] != checked[key] for key in ("coverage", "firstOutside", "wholeCaller", "javaScheduleDenominator"))
            or any(q["id"] != old["id"] or q["sides"] != old["sides"] or q["verdict"] != old["verdict"]
                   for q, old in zip(finite, [q for q in prior["qualifiedQuestions"] if q["id"] != claim], strict=True))
            or checked["receipt"] not in markdown or checked["publicEntry"]["receipt"] not in markdown):
        raise ValueError("the ordinary publication differs from the independent readback or the prior caller claims")
    result = {"seal": report["sealSha256"], "reviews": report["denominator"]["byOutcome"], "job": job,
            "collectorSha256": attempt["receiptSha256"], "outputs": len(collector.outputs), "usage": collector.receipt["usage"],
            "originalAggregate": original["verdict"], "currentAggregate": qualified["verdict"],
            "historicalCallerQuestions": len(finite), "pairedStrictProofs": published["pairedProductProofs"],
            "coverage": checked["coverage"], "entry": checked["entry"], "firstOutside": checked["firstOutside"],
            "publicEntry": checked["publicEntry"], "wholeCaller": checked["wholeCaller"],
            "javaScheduleDenominator": checked["javaScheduleDenominator"]}
    if number == "5":
        registration = plan["registration"]
        commissioning = registration["commissioning"]
        for key in ("collector", "fixture", "firstAttempt"):
            record = commissioning[key]
            if digest(within(ROOT, record["path"])) != record["sha256"]:
                raise ValueError("the registered mailbox input differs: " + record["path"])
        commissioned, files = verified_collection(read(ROOT / commissioning["collector"]["path"]))
        fixture, = (p for name, p in files.items() if Path(name).name == "result.json")
        executor = registration["executor"]
        if (read(fixture)["sharedSemanticsSha256"] != executor["sha256"]
                or executor not in read(directory / plan["route"]["frameQuestion"])["proofInputs"]
                or indexed["remainingPremises"] != checked["remainingPremises"]
                or any(checked[k] not in indexed["receipts"] or checked[k] not in markdown
                       for k in ("bindings", "returnTypeEvidence", "returnClasses"))):
            raise ValueError("the two subjects used different executors or the index lost the narrowed return evidence")
        result.update(fixtureJob=commissioned["id"], executor=executor, unchangedControls=checked["unchangedControls"],
                      entryConditions=checked["entryConditions"], remainingPremises=checked["remainingPremises"],
                      callerProjections=checked["callerProjections"], projectionOrder=checked["projectionOrder"],
                      returnTypeEvidence=checked["returnTypeEvidence"], returnClasses=checked["returnClasses"])
    return result


def release_claims(report, case, prior, collector, question, sources):
    """Republish the original claims and check each subject row against its own domain and control."""
    published, markdown, summary = republish_collected(case, collector, sources)
    transfer = published["conditionalFrameTransfer"]
    if (transfer != prior["conditionalFrameTransfer"] or published["qualifiedQuestions"] != prior["qualifiedQuestions"]
            or published["planRevision"] != prior["planRevision"] or published["pairedProductProofs"]
            or any(summary["strictProductProofs"].values())):
        raise ValueError("the sealed claims, controls or first plan amendment differ on publication")
    subjects = summary["positions"][0]["subjectEvidence"]["subjects"]
    subject, = (s for s in subjects if s["id"] == question["subject"])
    indexed = {r["id"]: r for r in subject["evidence"]}
    if set(transfer["byClaim"]) != set(question["claims"].values()):
        raise ValueError("the publication changed the set of registered release claims")
    for claim, counts in transfer["byClaim"].items():
        row = indexed[claim]
        required = [transfer[key] for key in ("receipt", "bindings", "returnTypeEvidence", "returnClasses", "prefixGraph")
                    if key in transfer]
        required.append(transfer["publicEntry"]["receipt"])
        if (row["coverage"] != counts or row["verdict"] != "established" or row["strict"]
                or any(link not in row["receipts"] or link not in markdown for link in required)
                or any(row[k] != transfer[k] for k in ("firstOutside", "wholeCaller", "javaScheduleDenominator",
                                                        "remainingPremises", "publicEntry"))):
            raise ValueError("the subject index lost the domain, evidence or boundary of " + claim)
    open_claims = [q["id"] for q in published["qualifiedQuestions"] if q["verdict"] == "open"]
    paired = [q["id"] for q in published["qualifiedQuestions"]
              if q["verdict"] == "established" and q["evidenceClass"] == "finite original JVM" and q["pairedReceipt"]]
    if set(open_claims) != set(question["openHistories"]):
        raise ValueError("an original history changed disposition on readback")

    return {"seal": report["sealSha256"], "job": collector.receipt["id"], "collectorSha256": transfer["collectorSha256"],
            "outputs": len(collector.outputs), "usage": collector.receipt["usage"], "coverage": transfer["coverage"],
            "byClaim": transfer["byClaim"], "openHistories": open_claims, "pairedCallerQuestions": paired,
            "pairedStrictProofs": published["pairedProductProofs"], "mutationsRejected": transfer["mutationsRejected"],
            "publicEntry": transfer["publicEntry"], "firstOutside": transfer["firstOutside"],
            "remainingPremises": transfer["remainingPremises"], "wholeCaller": transfer["wholeCaller"],
            "javaScheduleDenominator": transfer["javaScheduleDenominator"]}


def read_round_six():
    """Requalify both conditional claims and the five paired controls from the sealed collector."""
    report = sealed_round("6", "4ac514872a59855a493c4fa258ec7fb8e8e30dea0101c6018b30280baa651a59")
    case, prior, collector = sealed_project_attempt(report)
    import case_helpers
    from io import BytesIO
    from zipfile import ZipFile
    from project_assessment import original_bytes

    question = read(ROOT / case / "callback-question.json")
    result = release_claims(report, case, prior, collector, question, [Path(v["path"]) for v in question["frozen"].values()])
    transfer = prior["conditionalFrameTransfer"]
    # Replay the two static binding refusals from the original producer on the four collected classes.
    adapter = case / "public/adapter/callback_paths.py"
    if original_bytes(ROOT, collector.receipt["sourceCommit"], adapter) != (ROOT / adapter).read_bytes():
        raise ValueError("the negative control producer differs from the job source")
    with ZipFile(BytesIO(collector.output(str(case / transfer["bindings"])))) as archive:
        classes = {n.removesuffix(".class"): archive.read(n) for n in archive.namelist()}
    producer = case_helpers.load(ROOT / adapter)
    packet = json.loads(collector.output(str(case / transfer["receipt"])))
    for fault in ("wrong-bridge-target", "inverted-null-branch"):
        if producer.altered_binding(classes, question, fault) != packet["refused"][fault]:
            raise ValueError("the original bytecode control stopped elsewhere: " + fault)
    return {**result, "unchangedControls": packet["unchangedControls"]}


def read_round_seven():
    """Recover both public-entry claims and the sealed suffix they use, without changing either review."""
    report = sealed_round("7", "9f76dda5c91368b8c99a1628bd61bf8d52e0eb63a65a5b5f2f4346d84fa0d232")
    case, prior, collector = sealed_project_attempt(report)
    question = read(ROOT / case / "release-entry-question.json")
    registration = read(ROOT / case / "plan.json")["registration"]
    predecessor_seal = Path(question["suffixSeal"]["path"])
    previous = sealed_round("6", predecessor_seal.stem)
    _, earlier, earlier_collector = sealed_project_attempt(previous)
    sources = [Path(asset["path"]) for asset in registration["repairedView"]["assets"]]
    result = release_claims(report, case, prior, collector, question, [*sources, predecessor_seal, earlier_collector.directory])
    packet = json.loads(collector.output(str(case / prior["conditionalFrameTransfer"]["receipt"])))
    earlier_pairs = [q["id"] for q in earlier["qualifiedQuestions"]
                     if q["evidenceClass"] == "finite original JVM" and q["verdict"] == "established" and q["pairedReceipt"]]
    if (set(result["pairedCallerQuestions"]) != set(question["independentControls"])
            or earlier_pairs != registration["finiteCallerEvidence"]["matched"]
            or packet["suffixCoverage"] != earlier["conditionalFrameTransfer"]["coverage"]):
        raise ValueError("the public-entry assessment has different controls or a different predecessor")
    return {**result, "unchangedControls": packet["controls"], "earlierPairedCallerQuestions": earlier_pairs,
            "earlierSeal": previous["sealSha256"], "earlierJob": earlier_collector.receipt["id"],
            "overlapWitness": packet["overlapWitness"], "refusals": packet["refused"]}


def replay_public_frames(case, line, primary, question, histories, jdk):
    """Replay the supplied instruction edges from original bytes without exploring new schedules."""
    from io import BytesIO
    from zipfile import ZipFile
    import case_helpers
    from project_assessment import original_bytes

    directory = ROOT / case
    plan = read(directory / "plan.json")
    asset, = (r for r in plan["registration"]["repairedView"]["assets"] if r["role"] == "original-classes")
    app = original_bytes(ROOT, primary.receipt["sourceCommit"], Path(asset["path"]))
    if hashlib.sha256(app).hexdigest() != asset["sha256"]:
        raise ValueError("different registered Jackson class archive")
    leaf = original_bytes(ROOT, line, case / "leaf-definition.zip")
    base = jdk.expanduser() / "jmods/java.base.jmod"
    if not base.is_file():
        raise ValueError("--jdk must name a JDK with the registered java.base classes in jmods/java.base.jmod")
    classes = {}
    with ZipFile(BytesIO(app)) as product, ZipFile(BytesIO(leaf)) as callback, ZipFile(base) as platform:
        for name, expected in question["loadedClasses"].items():
            owner = name.replace(".", "/")
            member = owner + ".class"
            if name.startswith("java."):
                raw = platform.read("classes/" + member)
            elif name in question["productMembers"]["fix"]:
                raw = product.read(member)
            else:
                raw = callback.read(member)
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError("class differs from its recorded defining loader: " + name)
            classes[owner] = raw

    steps = case_helpers.load(directory / "public/adapter/leaf_steps.py")
    code = steps.bind(classes)
    checked = {}
    for name, row in histories["claims"].items():
        table = json.loads(gzip.decompress(primary.output(str(case / row["localFrames"]))))
        stacks = {tuple(key): stack for key, stack in table["frames"]}
        stacks["idle", 0] = []
        for (key, cell, select), (target, new_cell, event, payload) in table["moves"]:
            frames = tuple(steps.Frame(method, pc, tuple(locals_), tuple(stack))
                           for method, pc, locals_, stack in stacks[tuple(key)])
            actual = steps.advance(code, frames, cell, select)
            expected = (stacks[tuple(target)], new_cell, event, payload)
            # JSON also distinguishes a boolean CAS result from the integer reference word 1.
            if steps.view(actual[0]) != tuple(target) or json.dumps(actual) != json.dumps(expected):
                raise ValueError(f"{name} original instruction disagrees with the collected edge at {key}")
        checked[name] = len(table["moves"])
    return {"classDigests": question["loadedClasses"], "methods": len(steps.METHODS), "checkedLocalEdges": checked}


def read_round_eight(jdk=None):
    """Reopen the two original collectors and reproduce the repaired public-history verdicts."""
    report = sealed_round("8", "e54d13f17a8b65fe74cb2abc6f079dc03c270311cdd9cbdd953f07d47181d339")
    case, first_review, primary = sealed_project_attempt(report)
    from project_assessment import original_bytes
    from project_evidence import JobOutput

    directory = ROOT / case
    question = read(directory / "permission-history.json")
    readback_dir = directory / "readback"
    record = read(readback_dir / "collector.json")
    registration = read(readback_dir / "question.json")
    second = JobOutput(ROOT, record["job"], {"where": "other-head", "commit": record["collectorCommit"]})
    for name in ("review.md", "subject-evidence.json", "readback/collector.json"):
        if (directory / name).read_bytes() != original_bytes(ROOT, report["line"], case / name):
            raise ValueError(f"round 8 differs from its sealed publication at {name}")
    original_archive = ROOT / registration["originalReceipt"]["path"]
    if (digest(original_archive) != registration["originalReceipt"]["sha256"]
            or gzip.decompress(original_archive.read_bytes()) != primary.raw
            or gzip.decompress((readback_dir / record["archive"]).read_bytes()) != second.raw):
        raise ValueError("a retained collector differs from the original round 8 job")
    for ref in registration["support"]:
        source = original_bytes(ROOT, second.receipt["sourceCommit"], Path(ref["path"]))
        if hashlib.sha256(source).hexdigest() != ref["sha256"]:
            raise ValueError("different support at the independent job source: " + ref["path"])
    reread, = second.outputs
    independent = json.loads(second.output(reread))

    published, markdown, summary = republish_collected(case, primary, [Path(question["model"]["path"])])
    histories = published["permissionHistories"]
    if (histories != first_review["permissionHistories"] or published["qualifiedQuestions"] != first_review["qualifiedQuestions"]
            or published["planRevision"] != first_review["planRevision"] or any(summary["strictProductProofs"].values())):
        raise ValueError("the original public-history verdicts, controls or plan have changed")
    subject, = (s for s in summary["positions"][0]["subjectEvidence"]["subjects"] if s["id"] == question["subject"])
    rows = {r["id"]: r for r in subject["evidence"]}
    claims = {}
    for name, history in histories["claims"].items():
        row = rows[name]
        packet = json.loads(primary.output(str(case / history["receipt"])))
        expected = {"coverage": packet["coverage"], "reachableSha256": packet["reachableSha256"]}
        receipts = {k: history[k] for k in ("receipt", "localFrames", "independentCover", "observer")}
        links = [*receipts.values(), histories["wholeCaller"]["receipt"]]
        if (independent["claims"][name] != expected or str(case / history["independentCover"]) != reread
                or row["verdict"] != "established" or row["strict"] or row["implementationSides"] != ["fix"]
                or row["coverage"] != expected["coverage"] or row["graphSha256"] != expected["reachableSha256"]
                or row["control"] != question["claims"][name]["control"] or row["domain"] != question["claims"][name]["domain"]
                or row["assumptions"] != question["trustedOperations"] or row["wholeCaller"] != histories["wholeCaller"]
                or any(link not in row["receipts"] or f"]({link})" not in markdown for link in links)):
            raise ValueError("the independent cover or published scope differs for " + name)
        claims[name] = {**expected, "domain": row["domain"], "control": row["control"], "receipts": receipts,
                        "localFrames": packet["localFrames"],
                        "localSteps": packet["localSteps"], "events": packet["events"], "seconds": packet["seconds"],
                        "peakProcessKiB": packet["peakProcessKiB"], "rejected": sorted(packet["rejected"]),
                        "witnesses": sorted(packet["witnesses"])}
    questions = published["qualifiedQuestions"]
    paired = [q["id"] for q in questions if q["verdict"] == "established" and q["pairedReceipt"]]
    open_claims = [q["id"] for q in questions if q["verdict"] == "open"]
    if (set(claims) != set(question["claims"]) or set(paired) != {"q3", "q4", "q19", "q20"}
            or set(open_claims) != {"q10", "q11", "q12"} or published["primaryOutcome"] != "open"):
        raise ValueError("a round 8 claim, paired JVM control or original open history changed disposition")
    jobs = [{"job": col.receipt["id"], "source": col.receipt["sourceCommit"], "receiptSha256": hashlib.sha256(col.raw).hexdigest(),
             "outputs": len(col.outputs), "stepSeconds": [s["wallSeconds"] for s in col.receipt["steps"]],
             "usage": col.receipt["usage"]} for col in (primary, second)]
    result = {"seal": report["sealSha256"], "case": str(case), "revisions": published["revisions"], "subject": subject["id"],
              "claims": claims, "jobs": jobs, "roundCost": report["costs"]["totals"], "pairedJvmControls": paired,
              "openHistories": open_claims, "wholeCaller": histories["wholeCaller"], "assumptions": histories["assumptions"]}
    if jdk is not None:
        result["originalInstructions"] = replay_public_frames(case, report["line"], primary, question, histories, jdk)
    return result


def read_round_three():
    """Check both dispositions and replay the collected, fixed-side prefix projections without running Java or TLC."""
    report = sealed_round("3", "c69fc957c6844e1717cac5b8bce243ec674ae5d681e0714b5d0c8742a208c1d8")
    sys.path.insert(0, str(ROOT / "examples/tools"))
    from project_assessment import original_bytes
    from project_evidence import JobOutput
    import project_protocol

    jackson, reactor = report["members"]
    evidence = jackson["outcome"]["evidence"]
    case = Path(evidence["review"]).parent
    def landed(name):
        return original_bytes(ROOT, evidence["commit"], case / name)

    review_bytes = landed("review.json")
    if hashlib.sha256(review_bytes).hexdigest() != evidence["reviewSha256"]:
        raise ValueError("the Jackson review differs from the sealed disposition")
    review = json.loads(review_bytes)
    prefix_receipt = landed("prefix-collector.json")
    prefix_job = json.loads(prefix_receipt)["id"]
    attempts = [*review["attempts"], *review["protocolModel"]["attempts"],
                {"job": prefix_job, "receiptSha256": hashlib.sha256(prefix_receipt).hexdigest()}]
    collectors = {}
    jobs = []
    for attempt in attempts:
        source = JobOutput(ROOT, attempt["job"])
        if hashlib.sha256(source.raw).hexdigest() != attempt["receiptSha256"]:
            raise ValueError(f"{attempt['job']}: the original collector differs")
        collectors[attempt["job"]] = {p: source.output(p) for p in source.outputs}
        jobs.append({"job": attempt["job"], "status": source.receipt["status"], "outputs": len(source.outputs),
                     "source": source.receipt["sourceCommit"], "receiptSha256": attempt["receiptSha256"]})

    spec_raw = landed("prefix-inputs.json")
    spec_sha = hashlib.sha256(spec_raw).hexdigest()
    spec = json.loads(spec_raw)
    reg_raw = landed("protocol-question.json")
    reg = json.loads(reg_raw)
    worker = case / "prefix_readback.py"
    recorded = json.loads(prefix_receipt)
    if (spec["revisions"] != review["revisions"] or spec["protocolRegistrationSha256"] != hashlib.sha256(reg_raw).hexdigest()
            or original_bytes(ROOT, recorded["sourceCommit"], case / "prefix-inputs.json") != spec_raw
            or original_bytes(ROOT, recorded["sourceCommit"], worker) != (ROOT / worker).read_bytes()
            or [s["run"] for s in recorded["job"]["spec"]["steps"]] != [f"python3 {worker} {spec_sha}"]):
        raise ValueError("the original prefix check used different inputs or code")
    for key in ("java", "model"):
        binding = spec[key]
        if not any((j["job"], j["source"], j["receiptSha256"], j["status"]) ==
                   (binding["job"], binding["sourceCommit"], binding["receiptSha256"], "passed") for j in jobs):
            raise ValueError(f"the original {key} collector differs from the prefix registration")
    bound_files = {k: v for key in ("java", "model") for k, v in collectors[spec[key]["job"]].items()}
    for path, sha in spec["inputs"].items():
        if hashlib.sha256(bound_files[str(case / path)]).hexdigest() != sha:
            raise ValueError(f"{path}: prefix input differs from its collector")

    model = case / "runs" / spec["model"]["job"] / "protocol"
    output = bound_files[str(model / "tlc-output.txt")].decode()
    dump = bound_files[str(model / "states.txt")].decode()
    model_result = json.loads(bound_files[str(model / "result.json")])
    graph = project_protocol.exploration(reg, output, dump, model_result["exitCode"])
    if (reg["implementationSides"] != [] or model_result["exploration"] != graph
            or model_result["registrationSha256"] != spec["protocolRegistrationSha256"]):
        raise ValueError("the model graph differs from its bound registered exploration")
    address = case / "runs" / prefix_job / "prefixes.json"
    prefix_bytes = collectors[prefix_job][str(address)]
    projection = json.loads(prefix_bytes)
    controls = ["q3", "q4", "q7"]
    claims = {q["id"]: q for q in review["claims"]}
    observed = json.loads(bound_files[str(case / "runs" / spec["java"]["job"] / "observations.json")])
    actual = {(r["id"], r["side"]): r["outcome"] for r in observed["deployments"]["pins"]["observations"]}
    if (projection["inputSha256"] != spec_sha or projection["unchangedControls"] != controls
            or any(claims[q]["paired"]["status"] != "established" or
                   actual[q, "parent"] != actual[q, "fix"] for q in controls)):
        raise ValueError("the prefix result lacks its registration or its unchanged controls")
    scope = replay_marked_prefixes(case, worker, bound_files, spec, dump, graph, prefix_bytes)
    q8, = (q for q in review["claims"] if q["id"] == "q8")
    refused = reactor["outcome"]
    if (refused["state"] != "refused" or refused["blocker"] != "view" or reactor["entry"] or reactor["case"]
            or any(s["kind"] != "open" for s in q8["sides"].values())):
        raise ValueError("a sealed open obligation or pre-execution refusal differs")
    return {"seal": report["sealSha256"], "reviews": report["denominator"]["byOutcome"], "jobs": jobs,
            "jackson": {**scope, "originalControls": projection["unchangedControls"], "sealedModelStatus": review["protocolModel"]["status"],
                        "modelStatus": graph["status"], "implementationScope": projection["limit"], "firstOpen": q8["sides"]["fix"]["blocker"]},
            "reactor": {"state": refused["state"], "reason": refused["why"], "fieldOperationsMeasured": 0}}


def replay_marked_prefixes(case, worker, bound_files, spec, dump, graph, prefix_bytes):
    """Re-read each fixed-side trace with both marks and require exactly those paths in the collector."""
    import proof_coverage

    # Reuse only the two pure functions mapping recorded events to the job's model edges.
    loader = importlib.util.spec_from_file_location("original_prefix_readback", ROOT / worker)
    mapper = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(mapper)
    transitions = mapper.graph_of(dump)
    schedules = case / "runs" / spec["java"]["job"] / "schedules"
    ledger = json.loads(bound_files[str(schedules / "index.json")])
    rows = [r for r in ledger["schedules"] if r["id"].startswith("fix-")]
    expected = {}
    for row in rows:
        raw = bound_files[str(schedules / row["trace"])]
        if hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("an original fixed-side trace differs from its ledger")
        for mark in (1, 2):
            steps = mapper.prefix(raw.decode().splitlines(), transitions, mark, row["witnesses"])
            expected[row["trace"], mark] = (row["sha256"], steps)
    projection = json.loads(prefix_bytes)
    paths = proof_coverage.index_cover(expected, projection["prefixes"], lambda p: (p["trace"], p["select"]))
    if (not ledger["complete"] or len(expected) != 2 * len(rows) or projection["implementationSides"] != ["fix"]
            or projection["revisions"] != spec["revisions"] or any(projection[k] != spec[k] for k in ("model", "java"))
            or any(expected[key] != (p["sha256"], p["edges"]) for key, p in paths.items())):
        raise ValueError("the collected projection differs from the repaired JVM traces")
    covered = {tuple(e) for _, steps in expected.values() for e in steps}
    scope = {"originalSchedules": len(rows), "selectedHistories": len(paths), "distinctObservedEdges": len(covered),
             "abstractEnabledEdges": graph["successorCover"]["enabledTransitions"],
             "distinctObservedStates": len({s for a, _, b in covered for s in (a, b)}),
             "abstractSemanticStates": graph["successorCover"]["semanticStates"]}
    if any(projection[k] != v for k, v in scope.items()):
        raise ValueError("published coverage totals differ from the replay")
    return {**scope, "instructionStops": sum(r["instructionStops"] for r in rows),
            "markSwapRefusals": sum(bool(r.get("markSwapRejected")) for r in rows)}


def read_field_order():
    """Reopen the two collected class files and both JVM controls without a compiler or Java installation."""
    sys.path[:0] = [str(ROOT / "examples/tools"), str(ROOT / "lib/python"), str(ROOT / "llm-dlc/tools")]
    from targets import field_order, memory_order

    index = read(HERE / "round-4/field-jobs.json")
    job, files = verified_collection(index["fieldOrder"])
    record_file, = (path for path in files.values() if path.name == "result.json")
    folder = ROOT / "examples/651-volatile-publication"
    record = read(record_file)
    spec, seal = memory_order.contract(folder, read(folder / "target.json"))
    if (record["contractSha256"] != seal or record["receiver"] != spec["owner"] or record["domain"] != spec["domain"]
            or job["status"] != "passed" or len(job["steps"]) != 2 or job.get("fulfillment", {}).get("state") != "fulfilled"
            or any(s["exitCode"] != 0 for s in job["steps"])):
        raise ValueError("the original field-order questions or their independent rebuild do not match")
    sources = (memory_order, field_order, memory_order.runtime_jar, memory_order.runtime,
               memory_order.workflow_ingest, field_order.proof_coverage)
    for module in sources:
        path = Path(module.__file__).resolve().relative_to(ROOT)
        if not original_input(str(path), record["methodSha256"][path.name], job["sourceCommit"]):
            raise ValueError(f"the registered field-order checker differs at {path}")
    rows = {}
    for q in spec["claims"]:
        binding = record["bindings"][q["bindingTask"]]
        class_path = record_file.parent.relative_to(ROOT) / "classes" / (binding["classSha256"] + ".class.gz")
        raw = gzip.decompress(files[str(class_path)].read_bytes())
        if (hashlib.sha256(raw).hexdigest() != binding["classSha256"] or any(binding[k] != spec[k] for k in ("compileJdk", "jdk"))
                or any(c["classSha256"] != binding["classSha256"] for c in binding["originalJVMControls"])):
            raise ValueError("recorded class, executing JVM or runtime control differs for " + q["id"])
        actors = field_order.actors_from_class(raw, spec["owner"], q["actors"])
        if [[access.field for access in a.accesses] for a in actors] != q["fields"]:
            raise ValueError("the compiled field identities differ for " + q["id"])
        saved = record["claims"][q["id"]]
        replay = field_order.check_histories(actors, saved["histories"])
        if (saved["bindingTask"] != q["bindingTask"] or
                any(saved[k] != v for k, v in replay.items()) or
                saved["methods"] != {a.method: {"codeSha256": a.code_sha256, "accesses": [v._asdict() for v in a.accesses]} for a in actors}
                or memory_order.fault_controls(actors, replay) != saved["faultControls"]
                or (replay["returns"], replay["happensBeforeConsistentReturns"], replay["java"]) !=
                   (q["expectedReturns"], q["expectedHappensBefore"], q["expectedJava"])):
            raise ValueError("the collected field-order evidence differs for " + q["id"])
        for c in q["serial"]:
            first = c["first"]
            _, _, serial = field_order.execution(actors, [first] * 2 + [1 - first] * 2)
            samples = [r["result"] for r in binding["originalJVMControls"] if r["selector"] == c["selector"]]
            if serial != c["returns"] or samples != [c["result"]]:
                raise ValueError("missing or changed serial control for " + q["id"])
        rows[q["id"]] = {k: replay[k] for k in ("prefixes", "enabledTransitions", "terminalHistories", "returns",
                                                "happensBeforeConsistentReturns", "java")}
        rows[q["id"]]["firstRace"] = next(({"order": h["order"], "events": [h["events"][i] for i in h["races"][0]]}
                                           for h in replay["histories"] if h["races"]), None)
        rows[q["id"]]["rejectedFaults"] = list(saved["faultControls"])
    strict, outputs = verified_collection(index["serial"])
    receipt_file, = (p for p in outputs.values() if p.name == "result.json" and p.parent.parent.name == "serial-values")
    numbered = read(receipt_file)
    claim = numbered["claim"]["statement"]
    pipeline = numbered["attempt"]["pipeline"]
    if (numbered["attempt"]["engine"] != "native" or claim["gaps"] != "strict" or claim["task"] != "serial-values"
            or claim["target"] != "litmus.Mailbox#serial(I)I" or claim["claim"]["sha256"] != digest(folder / "claims/serial-values.json")
            or pipeline["jobId"] != strict["id"] or pipeline["sourceCommit"] != strict["sourceCommit"]):
        raise ValueError("the numbered serial control differs from its registered caller or collector")
    return {"job": job["id"], "steps": [s["wallSeconds"] for s in job["steps"]], "peakBytes": job["usage"]["peakMemoryBytes"],
            "claims": rows, "serial": {"job": strict["id"], "jobStatus": strict["status"],
            "conclusion": numbered["conclusion"]["status"], "vacuous": numbered["conclusion"]["vacuous"],
            "bounds": claim["claim"]["bounds"]}}


def read_atomics():
    """Recover the native decisions and independent JVM observations from each numbered attempt."""
    index = read(HERE / "round-2/atomic-jobs.json")
    rows = []
    for entry in index["jobs"]:
        job, files = verified_collection(entry)
        tasks = {}
        for name, path in files.items():
            if path.name != "result.json" or "/receipts/" not in name:
                continue
            receipt = read(path)
            claim = receipt["claim"]["statement"]["claim"]
            task, attempt = claim["task"], receipt["attempt"]["id"]
            prefix = Path(name).parent
            journal = prefix.parent / "executions" / attempt
            raw, = read(files[(journal / "checker.json").as_posix()])["outcomes"]
            execution = read(files[(journal / "attempt.json").as_posix()])
            checker = execution["checker"]
            decision = receipt["conclusion"]
            verdicts = {"verified": "established", "violation": "refuted", "unverifiable": "unresolved"}
            if (task in tasks or prefix.name != attempt or execution["claimKey"] != claim["key"]
                    or receipt["attempt"]["pipeline"]["jobId"] != job["id"]
                    or checker["commit"] != job["sourceCommit"] or checker["libTree"] != job["jvmcontract"]["libTree"]
                    or raw["stated"]["checker"]["engine"] != "native" or raw["stated"]["gap_mode"] != "strict"
                    or (raw["assume"], raw["assert"]) != (claim["assume"], claim["assert"])
                    or verdicts[raw["verdict"]] != decision["status"]):
                raise ValueError(f"{name}: the raw native result or claim binding differs")
            controls = read(files[(prefix / "records/controls.json").as_posix()])["records"]
            measured = {}
            for control in controls:
                observations = control["observations"]
                if (control["status"] != "exited" or control["exitCode"] != 0 or control["revision"] in measured
                        or any(type(r.get("input")) is not int or type(r.get("result")) is not int for r in observations)
                        or [r["input"] for r in observations] != list(range(14))):
                    raise ValueError(f"{name}: incomplete original JVM control")
                measured[control["revision"]] = [r["result"] for r in observations]
            if set(measured) != set(receipt["claim"]["target"]["revisions"]):
                raise ValueError(f"{name}: the independent JVM did not run every declared revision")
            tasks[task] = {"status": decision["status"], "expectation": decision["expectation"],
                           "vacuous": decision["vacuous"], "claimKey": claim["key"], "firstStop": raw.get("problem"),
                           "replay": receipt["evidence"].get("replay"), "jvmValues": measured,
                           "jdkRelease": checker["jdkRelease"],
                           "entryClasses": {rev: binding["classSha256"] for rev, binding in checker["entryBindings"].items()},
                           "classpath": {rev: [a["sha256"] for a in jars] for rev, jars in checker["classpath"].items()}}
            if raw.get("counterexample"):
                candidate = raw["counterexample"]
                tasks[task]["witness"] = {"inputs": candidate["inputs"], "outcome": candidate["outcome"]}
            if claim.get("expectedRefusal") and decision["expectation"] == "yes" and raw.get("problem") != claim["expectedRefusal"]:
                raise ValueError(f"{name}: matched a different refusal")
        rows.append({"job": job["id"], "source": job["sourceCommit"], "status": job["status"], "tasks": tasks,
                     "steps": [{"name": s["name"], "status": s["status"], "exit": s["exitCode"],
                                "seconds": s["wallSeconds"]} for s in job["steps"]],
                     "peakBytes": job["usage"]["peakMemoryBytes"]})
    if "audit" in index:
        audit, files = verified_collection(index["audit"])
        report = read(files[(HERE / "round-2/qualified.json").relative_to(ROOT).as_posix()])
        fresh = report["freshWitness"]
        path = files[fresh["path"]]
        packet = read(path)
        mutant = rows[-1]["tasks"]["wrong-array"]
        if (audit["status"] != "passed" or report["measurements"] != rows or fresh["sha256"] != digest(path)
                or packet["reproduced"] is not True or packet["inputs"] != mutant["witness"]["inputs"]
                or packet["jdkRelease"] != mutant["jdkRelease"] or packet["claimKey"] != mutant["claimKey"]
                or packet["sides"]["redirected"]["entryClassSha256"] != mutant["entryClasses"]["redirected"]
                or packet["sides"]["redirected"]["classpath"] != mutant["classpath"]["redirected"]
                or packet["sides"]["redirected"]["values"] != fresh["values"] or fresh["values"] != [12, None]):
            raise ValueError("the fresh JVM witness or audited measurements differ from the sealed originals")
    return rows


def replay_atomics():
    """Requalify the sealed outputs and replay the solver's typed wrong-array input in a fresh JVM."""
    opening, measured = read_atomics()
    before = opening["tasks"]["cells"]
    tasks = measured["tasks"]
    expected = {"cells": "established", "wrong-array": "refuted", "weak": "unresolved"}
    if (before["status"] != "unresolved" or "MethodHandles.arrayElementVarHandle" not in before["firstStop"]
            or {name: row["status"] for name, row in tasks.items()} != expected
            or any(row["expectation"] != "yes" or row["vacuous"] for row in tasks.values())
            or before["claimKey"] != tasks["cells"]["claimKey"] or before["claimKey"] != tasks["wrong-array"]["claimKey"]):
        raise ValueError("the sealed opening or one of the registered native outcomes differs")
    original = before["jvmValues"]["original"]
    changed = tasks["wrong-array"]["jvmValues"]["redirected"]
    differences = [(i, a, b) for i, (a, b) in enumerate(zip(original, changed, strict=True)) if a != b]
    candidate = tasks["wrong-array"]["witness"]
    if (any(before[key] != tasks["cells"][key] for key in ("entryClasses", "classpath", "jdkRelease"))
            or tasks["cells"]["jvmValues"]["original"] != original or differences != [(4, 201, 12)]
            or candidate != {"inputs": [{"name": "code", "type": "int", "value": 4}], "outcome": "12"}
            or tasks["wrong-array"]["replay"] != {"by": "jvm", "reproduced": True}):
        raise ValueError("the original JVM observation or typed native witness differs")
    with tempfile.TemporaryDirectory() as work:
        inputs = Path(work) / "inputs.json"
        inputs.write_text(json.dumps({"inputs": candidate["inputs"]}))
        replay = subprocess.run([sys.executable, str(BUILD), "650", "--task", "wrong-array",
                                 "--replay-witness", str(inputs)], cwd=ROOT, capture_output=True, text=True, check=True)
        review = json.loads(replay.stdout)
    folder = ROOT / "examples/650-reference-array-atomics"
    path = folder / review["path"]
    packet = read(path)
    side = packet["sides"]["redirected"]
    if (review["status"] != "witness-reproduced" or packet["reproduced"] is not True
            or packet["claimKey"] != tasks["wrong-array"]["claimKey"] or packet["inputs"] != candidate["inputs"]
            or packet["observations"] != ["result", "exception"] or side["values"] != [12, None]
            or packet["jdkRelease"] != tasks["wrong-array"]["jdkRelease"]
            or side["entryClassSha256"] != tasks["wrong-array"]["entryClasses"]["redirected"]
            or side["classpath"] != tasks["wrong-array"]["classpath"]["redirected"]
            or side["admitted"] is not True or side["satisfies"] is not False):
        raise ValueError("fresh original JVM did not reproduce the typed wrong-array witness")
    return {"measurements": [opening, measured], "differentSelectors": differences,
            "freshWitness": {"path": path.relative_to(ROOT).as_posix(), "sha256": digest(path), "values": side["values"],
                             "inputs": packet["inputs"], "entryClassSha256": side["entryClassSha256"]}}


def main():
    if sys.argv[1:2] == ["--read-round-8"]:
        args = argparse.ArgumentParser(description=read_round_eight.__doc__)
        args.add_argument("--jdk", type=Path, help="also replay each retained instruction edge with these original JDK classes")
        print(json.dumps(read_round_eight(args.parse_args(sys.argv[2:]).jdk), indent=2))
        return
    if sys.argv[1:] == ["--read-mailbox-history"]:
        print(json.dumps(read_mailbox_history(), indent=2))
        return
    if sys.argv[1:] == ["--read-round-7"]:
        print(json.dumps(read_round_seven(), indent=2))
        return
    if sys.argv[1:] == ["--read-public-exchange-entry"]:
        print(json.dumps(read_exchange_entry(), indent=2))
        return
    if sys.argv[1:] == ["--read-round-6"]:
        print(json.dumps(read_round_six(), indent=2))
        return
    if sys.argv[1:] == ["--read-guarded-delivery"]:
        print(json.dumps(read_guarded_delivery(), indent=2))
        return
    if sys.argv[1:] == ["--read-exchange"]:
        print(json.dumps(read_exchange(), indent=2))
        return
    if len(sys.argv) == 3 and sys.argv[1] in ("--exchange-fixture", "--read-exchange-fixture"):
        print(json.dumps(exchange_fixture(Path(sys.argv[2]), replay=sys.argv[1] == "--read-exchange-fixture"), indent=2))
        return
    if sys.argv[1:] == ["--read-round-4"]:
        print(json.dumps(read_frame_round("4", "ee44f0ab4600f6d7206c22ad761d1460f1310aa0ad223cd8053ca9890665f746"), indent=2))
        return
    if sys.argv[1:] == ["--read-round-5"]:
        print(json.dumps(read_frame_round("5", "23bdb7a2d9156d96fee49161969a140677e20340d5426128d07f6e0eb1be206c"), indent=2))
        return
    if sys.argv[1:] == ["--read-field-order"]:
        print(json.dumps(read_field_order(), indent=2))
        return
    if sys.argv[1:] == ["--read-round-3"]:
        print(json.dumps(read_round_three(), indent=2))
        return
    if sys.argv[1:] == ["--read-permission"]:
        print(json.dumps(read_permission(), indent=2))
        return
    if sys.argv[1:] == ["--check-transfer-setup"]:
        print(json.dumps(reactor_setup(), indent=2))
        return
    if sys.argv[1:] == ["--read-round-2"]:
        print(json.dumps(read_round_two(), indent=2))
        return
    if sys.argv[1:] == ["--read-results"]:
        print(json.dumps(read_results(), indent=2))
        return
    if sys.argv[1:] == ["--read-atomics"]:
        print(json.dumps(read_atomics(), indent=2))
        return
    if sys.argv[1:] == ["--replay-atomics"]:
        print(json.dumps(replay_atomics(), indent=2))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", choices=("baseline", "baseline-repeat", "qualified", "qualified-repeat"))
    parser.add_argument("number", choices=("342", "343", "344"))
    args = parser.parse_args()
    folder, = (ROOT / "examples").glob(args.number + "-*")
    prior = next(x for x in read(CAMPAIGN)["examples"] if str(x["example"]) == args.number)
    baseline = read(HERE / "first-read.json")
    implementation = {name: digest(ROOT / name) for name in baseline["methods"]}
    if args.trial.startswith("baseline") and implementation != baseline["methods"]:
        raise ValueError("the baseline job requires the original proof and publication methods")
    if args.trial.startswith("qualified"):
        for name in ("lib/python/proof_coverage.py", "examples/tools/targets/monitor_cover.py"):
            implementation[name] = digest(ROOT / name)
    out = HERE / "runs" / args.trial / args.number
    out.mkdir(parents=True, exist_ok=True)
    decisions, numbered = rerun(args.number, folder, read(folder / "target.json"), prior, out, args.trial)
    summary = {"schema": "concurrency-commissioning/v1", "example": args.number, "trial": args.trial,
               "targetSha256": digest(folder / "target.json"), "methods": implementation,
               "claims": decisions, "receipts": {p.relative_to(out).as_posix(): digest(p) for p in sorted(out.rglob("*"))
                                                  if p.is_file() and p.name != "summary.json"},
               "numberedReceipts": {p.relative_to(ROOT).as_posix(): digest(p) for p in numbered}}
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"{args.number}: {len(decisions)} registered verdicts reproduced")


if __name__ == "__main__":
    main()
