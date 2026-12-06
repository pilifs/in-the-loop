"""Read the qualified two-frame result through the collector and preserve its conditional scope."""
from collections import Counter
from itertools import product
import json
import os
from pathlib import Path

from project_evidence import JobOutput, digest, job_setup, load, within
from project_pr import Problem, folder
from project_protocol import scalar_states, slot_permission
from slot_permission import ACTIONS, State


PROFILE = "compiled-pool-link-transfer/v1"
SCOPE = "two compiled steps from the registered post-exchange entry, sequentially consistent"


def require(condition, reason):
    if not condition:
        raise Problem(reason)


def indexed_prefixes(records, paths):
    indexed = {}
    for record in records:
        path = record["path"]
        require(isinstance(path, list) and all(type(actor) is int for actor in path),
                "a frame prefix requires integer actor labels")
        indexed[tuple(path)] = record
    require(len(records) == len(indexed) and set(indexed) == set(paths), "missing, repeated or extra actor-labelled prefix")
    return indexed


def check_marked_cases(packet, dump, question, cover):
    """Read all actor labels, marks, model projections and deliberate refusals from the collected bytes."""
    model_rows = scalar_states(dump)
    require(slot_permission.check(model_rows) == cover, "the registered permission cover differs from its complete dump")
    graph = {(r["previous"], r["action"]): State(*(r[k] for k in State._fields))
             for r in model_rows if r["action"] >= 0}
    roles = ("left", "right")
    cases = {(c["releaser"], c["replacement"]): c for c in packet["cases"]}
    require(len(cases) == len(packet["cases"]) == 4 and set(cases) == set(product(roles, ("A", "B"))),
            "missing or repeated releaser or pool identity")
    counts = Counter(releaserAndPoolCases=len(cases))
    for (role, pool), case in cases.items():
        release = roles.index(role)
        peer = 1 - release
        paths = ((), (release,), (peer,), (release, peer), (peer, release))
        projections = {r["selected"]: r for r in case["permissionChecks"]}
        require(set(projections) == {"detached", "fresh"} and len(case["permissionChecks"]) == 2,
                "both installations must be selected separately")
        rows = indexed_prefixes(case["frames"], paths)
        for selected, projection in projections.items():
            seen = indexed_prefixes(projection["prefixes"], paths)
            counts["selectedInstallationCases"] += 1
            counts["markedPrefixes"] += len(seen)
            counts["labelledMarkedEdges"] += len(seen) - 1
            counts["completeMarkedOrders"] += sum(len(path) == 2 for path in seen)
            for path in paths:
                stored, linked = release in path, peer in path
                row = rows[path]
                pcs = [None, None]
                pcs[release] = question["release"]["exit" if stored else "store"]
                pcs[peer] = question["link"]["exit" if linked else "cas"]
                require(all(type(i) is int for i in (*row["pcs"], *row["enabled"]))
                        and row["pcs"] == pcs and row["enabled"] == [actor for actor in range(2) if actor not in path],
                        f"wrong PCs or enabled labels at {role}/{pool}/{path}")
                peer_result = row["peerResult"]
                correct_result = (type(peer_result) is int and peer_result == 1) if linked else peer_result is None
                require(row["pendingLocation"] == ("local 1" if stored else "stack top")
                        and row["pending"] == {"identity": "A", "installation": "detached"}
                        and row["cell"] == ({"identity": pool, "installation": "fresh"} if linked else None)
                        and correct_result,
                        f"wrong ownership or result at {role}/{pool}/{path}")
                local = -1 if selected == "detached" else 1
                cell = (1 if pool == "A" else 2) * (-1 if selected == "fresh" else 1) if linked else 0
                state = State(cell, local if release == 0 else 0, local if release == 1 else 0,
                              False, False, selected == "detached" or linked, 0)
                require(state.conserved() and type(seen[path]["abstractState"]) is int
                        and seen[path]["abstractState"] == state.number(), "wrong marked abstract state")
                event, label = "entry after exchange", None
                if not path:
                    before = State(slot=local, chosen=selected == "detached")
                    exchange = release * len(ACTIONS) + ACTIONS.index("exchange")
                    require(graph[before.number(), exchange] == state and projection["postExchangeEdge"] ==
                            [before.number(), exchange, state.number()], "wrong post-exchange premise")
                elif path[-1] == peer:
                    event = ("select link " if selected == "fresh" else "link ") + pool
                    label = peer * len(ACTIONS) + ACTIONS.index(event)
                    require(graph[seen[path[:-1]]["abstractState"], label] == state, "wrong collected peer successor")
                else:
                    event = "stutter"
                    require(seen[path[:-1]]["abstractState"] == state.number(), "store did not stutter")
                require(type(seen[path]["label"]) is type(label) and (seen[path]["event"], seen[path]["label"]) == (event, label),
                        "wrong abstract edge label")
        faults = {"missing-peer": f"missing enabled actor {peer} at prefix ()"}
        if pool == "A":
            faults["same-pool-mark"] = (f"prefix {(peer, release)}: actor {release} "
                                        "locals[1].installation: expected detached, found fresh")
        require(case["rejectedControls"] == faults, "missing or different first refusal in a fault control")
        counts["rejectedMarkSubstitutions"] += "same-pool-mark" in faults
        counts["rejectedOmittedEdges"] += 1
    return dict(counts)


def unchanged_controls(question, claim, review, job):
    controls = question["independentControls"]
    eligible = set(review["environmentAdmission"]["eligible"])
    require(isinstance(controls, list) and controls and len(set(controls)) == len(controls)
            and claim["control"] == question["control"] and claim["control"] in controls
            and claim["id"] not in controls and {claim["id"], *controls} <= eligible,
            "a conditional proof needs separate admitted controls including the registered control")
    claims = {c["id"]: c for c in review["claims"]}
    for ident in controls:
        control = claims.get(ident, {})
        paired = control.get("paired") or {}
        expected = control.get("expected") or {}
        sides = control.get("sides") or {}
        require(control.get("role", "").lower() == "control" and paired.get("status") == "established"
                and paired.get("job") == job and set(expected) == set(sides) == {"parent", "fix"}
                and expected["parent"] == expected["fix"]
                and all(sides[s]["conclusion"] == "matched" and sides[s]["observation"] == expected[s] for s in sides),
                "unchanged control is open: " + ident)


def check_accessors(binding, registration, question, pinned):
    contract = json.loads(pinned(registration["atomicContract"]))
    original = json.loads(pinned(registration["qualifiedBindings"]))
    exchange = json.loads(pinned(registration["qualifiedExchange"]))["conclusion"]
    require(binding["bootstrapSha256"] == contract["bootstrapClassesSha256"] == original["bootstrapClassesSha256"]
            and binding["qualifiedExchange"] == registration["qualifiedExchange"]
            and exchange["status"] == "established" and exchange["vacuous"] is False
            and binding["jvmCoordinates"] == original["jvmReadback"], "wrong bootstrap classes or JVM binding")
    coordinates = binding["jvmCoordinates"]
    require(coordinates["arrayType"].replace(".", "/") == question["array"]["kind"]
            and int(coordinates["index"]) == question["array"]["index"]
            and int(coordinates["length"]) == question["array"]["length"], "wrong array identity or coordinate")
    modes = {m["mode"]: m for m in contract["accessModes"]}
    for name in ("compareAndSet", "getAndSet"):
        accessor = binding["accessors"][name]
        mode = modes[name]
        require(accessor["method"] == name and accessor["owner"] == contract["declaringAccessorClass"]
                and accessor["descriptor"] == mode["bootstrapDescriptor"] and accessor["pc"] == mode["pc"]
                and accessor["opcode"] == 0xb6
                and accessor["member"] == [mode["intrinsicOwner"], mode["intrinsic"], mode["intrinsicDescriptor"]],
                "wrong qualified array accessor: " + name)


def readback(root, pair, review, job, location):
    directory = root / folder(pair)
    plan = load(directory / "plan.json")
    qfile = within(directory, plan["route"]["frameQuestion"])
    question = load(qfile)
    attempts = [r for r in review["attempts"] if r["job"] == job]
    require(len(attempts) == 1, "the frame receipt needs its own collected attempt")
    row, = attempts
    collected = JobOutput(root, job, location)
    receipt = collected.receipt
    base = folder(pair) / "runs" / job
    def output(name):
        return json.loads(collected.output(str(base / name)))
    def pinned(record):
        data = within(root, record["path"]).read_bytes()
        require(digest(data) == record["sha256"], "digest differs for " + record["path"])
        return data
    require(digest(collected.raw) == row["receiptSha256"] and receipt["sourceCommit"] == row["sourceCommit"]
            and receipt["status"] == row["status"] == "passed" and receipt["fulfillment"]["state"] == "fulfilled"
            and receipt["job"]["spec"]["case"] == pair["entry"], "unfulfilled or foreign frame job")
    source = receipt["sourceCommit"]
    for name in ("plan", "handoff"):
        record = question[name]
        require(record["path"] == (folder(pair) / (name + ".json")).as_posix()
                and pinned(record) == (directory / (name + ".json")).read_bytes(),
                "wrong registered frame " + name)
    for path in (qfile, directory / "plan.json", directory / "handoff.json"):
        require(job_setup.shown(source, str(path.relative_to(root))) == path.read_bytes(),
                "the collector's source has another frame question, plan or handoff")
    inputs = {item["path"] for item in question["proofInputs"]}
    require(len(inputs) == len(question["proofInputs"]) and
            {"examples/tools/targets/frame_transfer.py", "lib/python/slot_permission.py"} <= inputs,
            "missing or duplicate registered frame-transfer implementation")
    for input_ in question["proofInputs"]:
        original = job_setup.shown(source, input_["path"])
        require(original is not None and digest(original) == input_["sha256"], "unbound frame-transfer checker input")
    packet = output("frame-transfer.json")
    binding = output("original-bindings.json")
    rel = str(Path("runs", job, "frame-transfer.json"))
    claim = next(c for c in review["claims"] if c["id"] == question["question"])
    evidence = claim["sides"]["fix"].get("conditionalTransfer", {})
    require(question["schema"] == PROFILE and packet["schema"] == "conditional-frame-transfer/v1"
            and packet["job"] == job and packet["sourceCommit"] == source and packet["revisions"] == review["revisions"] == question["revisions"]
            and packet["status"] == evidence.get("status") == "established" and evidence.get("receipt") == rel == claim["sides"]["fix"]["receipt"]
            and packet["scope"] == evidence.get("scope") == SCOPE and packet["open"] == question["exclusions"]
            and packet["claim"] == claim["id"] and claim["subjectId"] == question["subject"]
            and packet["questionSha256"] == digest(qfile.read_bytes())
            and packet["planSha256"] == review["planSha256"] == question["plan"]["sha256"]
            and packet["implementationSides"] == ["fix"] and packet["callerWideProof"] is False
            and packet["arbitraryJavaScheduleCount"] is None, "frame result does not bind the conditional registration")
    reg = plan["registration"]
    registered = next(c for c in plan["claims"] if c["id"] == claim["id"])
    require(question["implementationSides"] == registered["implementationSides"] == ["fix"]
            and registered["role"] == "Formal obligation" and registered["control"] == claim["control"]
            and question["roles"] == {role: env["task"] for role, env in plan["environments"].items()}
            and set(registered["requiresRoles"]) <= set(question["roles"])
            and question["rolesToExchange"] == ["left", "right"]
            and question["poolIdentity"] == ["same", "distinct"] and question["selectedInstallation"] == ["detached", "fresh"]
            and packet["entry"] == question["entry"], "the conditional case partition or entry changed")
    previous_sites = json.loads(pinned(reg["deployment"]["instructionSites"]))
    for side, expected in reg["deployment"]["classSha256"].items():
        require(previous_sites["sides"][side]["classSha256"] == expected
                and previous_sites["sides"][side]["revision"] == review["revisions"][side], "wrong original class identity")
    require(packet["bindingsSha256"] == digest(collected.output(str(base / "original-bindings.json")))
            and binding["classSha256"] == reg["deployment"]["classSha256"] and binding["launchOrder"] == reg["deployment"]["launchOrder"]
            and binding["jdk"] == load(directory / "handoff.json")["jdk"], "wrong original deployment")
    check_accessors(binding, reg["deployment"], question, pinned)
    sites = {(s["method"], s["descriptor"], s["pc"]): s for s in binding["classInstructions"]}
    require(len(sites) == len(binding["classInstructions"]), "duplicate compiled frame instruction")
    spec_store, spec_cas = question["release"], question["link"]
    store = sites[spec_store["method"], spec_store["descriptor"], spec_store["store"]]
    cas = sites[spec_cas["method"], spec_cas["descriptor"], spec_cas["cas"]]
    load_site = sites[spec_store["method"], spec_store["descriptor"], spec_store["exit"]]
    branch = sites[spec_cas["method"], spec_cas["descriptor"], spec_cas["exit"]]
    require(store["owner"] == cas["owner"] == question["owner"] and store["opcode"] == 0x4c
            and (store["following"], cas["following"]) == (spec_store["exit"], spec_cas["exit"])
            and cas["opcode"] == 0xb6 and cas["member"] ==
            ["java/lang/invoke/VarHandle", "compareAndSet", "([Ljava/lang/Object;ILjava/lang/Object;Ljava/lang/Object;)Z"],
            "wrong compiled store or installing CAS")
    require(load_site["owner"] == branch["owner"] == question["owner"] and load_site["opcode"] == 0x2b
            and branch["opcode"] in (0x99, 0x9a) and store["code_sha256"] == load_site["code_sha256"]
            and cas["code_sha256"] == branch["code_sha256"] and packet["firstOutside"] == binding["firstOutside"]
            == {"release": f"PC {load_site['pc']} loads local 1", "link": f"PC {branch['pc']} branches on CAS success"},
            "the reported boundary differs from the next compiled instructions")
    require(packet["modelStates"] == reg["abstractModel"]["states"] and packet["model"] == reg["abstractModel"]["result"]
            and packet["firstPublicEntryStop"] == reg["wholeCallerStop"],
            "different permission model or public entry blocker")
    first_operation = json.loads(pinned(packet["firstPublicEntryStop"]))["firstOperation"]
    require(isinstance(first_operation, str) and first_operation, "missing first public-entry operation")
    unchanged_controls(question, claim, review, job)
    cover = json.loads(pinned(packet["model"]))["exploration"]["successorCover"]
    counts = check_marked_cases(packet, pinned(packet["modelStates"]).decode(), question, cover)
    return {"claim": claim["id"], "status": "established", "scope": packet["scope"], "entry": packet["entry"],
            "implementationSides": ["fix"], "job": job, "sourceCommit": source, "collectorSha256": row["receiptSha256"],
            "receipt": rel, "receiptSha256": digest(collected.output(str(base / "frame-transfer.json"))),
            "bindings": str(Path("runs", job, "original-bindings.json")), "bindingsSha256": packet["bindingsSha256"],
            "coverage": counts, "unchangedControls": question["independentControls"], "firstOutside": packet["firstOutside"],
            "publicEntry": {"status": "open", "receipt": os.path.relpath(root / reg["wholeCallerStop"]["path"], directory),
                            "firstOperation": first_operation},
            "wholeCaller": "open", "javaScheduleDenominator": None}


def attach(root, pair, review, view):
    """Attach this registered conditional evidence independently of the strict public-caller count."""
    directory = root / folder(pair)
    plan = load(directory / "plan.json")
    config = plan.get("route", {}).get("frameQuestion")
    if not config:
        return
    question = load(within(directory, config))
    if question.get("schema") != PROFILE:
        raise Problem("unsupported registered frame-transfer question")
    claims = [c for c in review["claims"] if c["id"] == question["question"]]
    require(len(claims) == 1, "the frame question must name one registered claim")
    claim, = claims
    observed = claim["sides"]["fix"]
    if not (summary := observed.get("conditionalTransfer")):
        return
    receipt = Path(summary["receipt"]).parts
    require(len(receipt) == 3 and receipt[0] == "runs" and receipt[2] == "frame-transfer.json",
            "conditional evidence is outside its own run")
    job = receipt[1]
    states = {r["id"]: r.get("result") for r in view["jobs"]}
    location = states.get(job)
    require(location and location.get("where") not in ("staged", "staged-elsewhere"),
            "collect the frame-transfer job before qualifying its conditional proof")
    try:
        result = readback(root, pair, review, job, location)
    except (KeyError, IndexError, TypeError, StopIteration) as exc:
        raise Problem(f"incomplete conditional frame evidence for {job}: {exc}") from exc
    review["conditionalFrameTransfer"] = result
    observed.update(kind="conditional compiled-step proof", conclusion="established", publicEntry=result["publicEntry"])
    observed.pop("blocker", None)
    claim["sides"]["parent"]["conclusion"] = "outside the registered local domain"
    qualified = next(q for q in review["qualifiedQuestions"] if q["id"] == claim["id"])
    qualified.update(verdict="established", expectedRelation="conditional preservation on fix",
                     evidenceClass="conditional compiled-step proof", firstOperation=None,
                     conditionalScope=result["scope"], entryConditions=result["entry"], publicEntry=result["publicEntry"])
    qualified["sides"]["fix"].update(outcome="established", receipt=result["receipt"])
    qualified["sides"]["parent"]["outcome"] = claim["sides"]["parent"]["conclusion"]
    review["evidenceClasses"] = dict(Counter(q["evidenceClass"] for q in review["qualifiedQuestions"]))
    review["metrics"]["sideConclusions"] = dict(Counter(s["kind"] for c in review["claims"] for s in c["sides"].values()))


def render(result):
    if not result:
        return []
    coverage = result["coverage"]
    return [
        f"## Conditional compiled proof · {result['claim']}", "",
        f"The repaired class preserves the detached installation in both orders of the store and peer link. "
        f"The checked domain is {result['scope']}. [Collected proof]({result['receipt']})", "",
        result["entry"], "",
        f"Selecting each installation covered {coverage['completeMarkedOrders']} orders, "
        f"{coverage['markedPrefixes']} prefixes and {coverage['labelledMarkedEdges']} labelled edges. "
        f"The next instructions are outside this result. {result['firstOutside']['release']}. "
        f"{result['firstOutside']['link']}. [Original instructions]({result['bindings']})", "",
        f"Deriving the entry from the public caller remains **{result['publicEntry']['status']}**. "
        f"{result['publicEntry']['firstOperation']} [First public-entry stop]({result['publicEntry']['receipt']})", "",
    ]
