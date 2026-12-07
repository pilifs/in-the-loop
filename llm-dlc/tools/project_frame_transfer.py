"""Qualify the collected two-frame interval from a saved exchange (v1) or its original call site (v2)."""
from collections import Counter
from dataclasses import asdict
from io import BytesIO
from itertools import product
import json
import os
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from project_evidence import JobOutput, digest, job_setup, load, within
from project_pr import Problem, folder
from project_protocol import scalar_states, slot_permission
from slot_permission import ACTIONS, State


PROFILE = "compiled-pool-link-transfer/v1"
SCOPE = "two compiled steps from the registered post-exchange entry, sequentially consistent"
EXCHANGE_PROFILE = "compiled-pool-link-transfer/v2"
EXCHANGE_SCOPE = "three compiled steps from the two registered atomic call sites, sequentially consistent"
CALLBACK_PROFILE = "compiled-double-release-entry/v1"
PUBLIC_RELEASE_PROFILE = "compiled-public-release-entry/v1"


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


def permission_graph(dump, cover):
    model_rows = scalar_states(dump)
    require(slot_permission.check(model_rows) == cover, "the registered permission cover differs from its complete dump")
    return {(r["previous"], r["action"]): State(*(r[k] for k in State._fields))
            for r in model_rows if r["action"] >= 0}


def check_marked_cases(packet, dump, question, cover):
    """Read all actor labels, marks, model projections and deliberate refusals from the collected bytes."""
    graph = permission_graph(dump, cover)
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


def exchange_rows(case, question, release, occupied, pool):
    """Follow each edge from its predecessor, retaining even a failed CAS or an empty exchange."""
    peer = 1 - release
    orders = ((release, release, peer), (release, peer, release), (peer, release, release))
    paths = sorted({order[:n] for order in orders for n in range(4)}, key=lambda p: (len(p), p))
    rows = indexed_prefixes(case["frames"], paths)
    original = {"identity": "A", "installation": "initial"} if occupied else None
    fresh = {"identity": pool, "installation": "peer"}
    release_sites, peer_sites = question["release"], question["link"]
    for path in paths:
        current = rows[path]
        cell, pending, success = original, None, None
        if path:
            before = rows[path[:-1]]
            cell, pending, success = before["cell"], before["pending"], before["peerResult"]
            if path[-1] == peer:
                success = int(cell is None)
                if success:
                    cell = fresh
            elif path.count(release) == 1:
                pending, cell = cell, None
        steps = path.count(release)
        pcs = [None, None]
        pcs[release] = release_sites[("exchange", "store", "exit")[steps]]
        pcs[peer] = peer_sites["exit" if peer in path else "cas"]
        enabled = [i for i in range(2) if path + (i,) in rows]
        require(current["pcs"] == pcs and current["enabled"] == enabled
                and all(type(i) is int for i in (*current["pcs"], *current["enabled"])),
                f"wrong exchange PCs or enabled labels at {path}")
        require(current["pendingLocation"] == ("before exchange", "stack top", "local 1")[steps]
                and current["cell"] == cell and current["pending"] == pending
                and type(current["peerResult"]) is type(success) and current["peerResult"] == success,
                f"wrong returned installation, cell or CAS result at {path}")
    return rows, paths


def check_exchange_cases(packet, dump, question, cover):
    graph = permission_graph(dump, cover)
    cases = {(c["releaseActor"], c["occupied"], c["replacement"]): c for c in packet["cases"]}
    require(len(cases) == len(packet["cases"]) == 8 and set(cases) == set(product((0, 1), (False, True), ("A", "B")))
            and all(type(r) is int and type(o) is bool for r, o, _ in cases), "wrong exchange case partition")
    counts = Counter(initialCases=len(cases))
    outcomes = {(r["initial"], r["firstAtomic"]): r for r in question["outcomes"]}
    require(len(outcomes) == len(question["outcomes"]) == 4, "incomplete registered caller projections")
    for (release, occupied, pool), case in cases.items():
        peer = 1 - release
        rows, paths = exchange_rows(case, question, release, occupied, pool)
        for path in (p for p in paths if len(p) == 3):
            row = rows[path]
            initial, first = ("A(i)" if occupied else "empty"), ("E" if path[0] == release else "C")
            pending, cell = row["pending"], row["cell"]
            saved = "null" if pending is None else {"initial": "A(i)", "peer": "P(j)"}[pending["installation"]]
            callback = "silent"
            if pending:
                name = "A" if pending["installation"] == "initial" else "P"
                callback = f"{name}(r,{str(cell is not None).lower()})"
            expected = {"initial": initial, "firstAtomic": first, "peer": bool(row["peerResult"]),
                        "link": "r" if row["peerResult"] else "IllegalStateException", "local1": saved,
                        "slot": "P(j)" if cell else "empty", "release": callback, "drain": "P(r,false)" if cell else "silent"}
            predicted = outcomes.get((initial, first), {})
            require(type(predicted.get("peer")) is bool and expected == predicted,
                    "the registered caller projection disagrees with the compiled endpoint")
        counts.update(completeOrders=3, prefixes=len(paths), labelledEdges=len(paths) - 1)
        selections = {p["selected"]: p for p in case["permissionChecks"]}
        require(len(selections) == len(case["permissionChecks"])
                and set(selections) == ({"initial", "peer"} if occupied else {"peer"}),
                "missing or repeated installation origin")
        for selected, projection in selections.items():
            record = indexed_prefixes(projection["prefixes"], paths)
            counts.update(selectedInstallationCases=1, completeMarkedOrders=3,
                          markedPrefixes=len(paths), labelledMarkedEdges=len(paths) - 1)
            def token(ref):
                if ref is None:
                    return 0
                return {"A": 1, "B": 2}[ref["identity"]] * (-1 if ref["installation"] == selected else 1)
            for path in paths:
                row = rows[path]
                pending = token(row["pending"])
                chosen = selected == "initial" or row["peerResult"] == 1
                state = State(token(row["cell"]), pending if release == 0 else 0, pending if release == 1 else 0,
                              False, False, chosen, 0)
                require(state.conserved() and type(record[path]["abstractState"]) is int
                        and record[path]["abstractState"] == state.number(), "wrong projected installation permission")
                event, label = "entry before exchange", None
                if path:
                    actor = path[-1]
                    predecessor = record[path[:-1]]["abstractState"]
                    if actor == release and path.count(release) == 2:
                        event = "stutter"
                        require(predecessor == state.number(), "the private store changed the permission")
                    else:
                        if actor == release:
                            event = "exchange"
                        else:
                            pick = selected == "peer" and row["peerResult"] == 1
                            event = ("select link " if pick else "link ") + pool
                        label = actor * len(ACTIONS) + ACTIONS.index(event)
                        require(graph.get((predecessor, label)) == state, "wrong collected exchange or link edge")
                require(type(record[path]["label"]) is type(label) and record[path]["label"] == label
                        and record[path]["event"] == event, "wrong permission label at an exchange prefix")
        faults = {"missing-peer": f"missing enabled actor {peer} at prefix ()"}
        if occupied and pool == "A":
            faults["same-pool-mark"] = (f"prefix {(release, peer, release)}: actor {release} "
                                        "locals[1].installation: expected initial, found peer")
        require(case["rejectedControls"] == faults, "different first refusal for an exchange falsifier")
        counts.update(rejectedOmittedEdges=1, rejectedMarkSubstitutions=int("same-pool-mark" in faults))
    return dict(counts)


def check_return_type(question, binding, handoff, class_archive, observation):
    """Bind the actual defining loader, class hierarchy and instructions to the original fixed archive."""
    from targets import frame_transfer, runtime_jar
    loader = question["loader"]
    owner, target, pool = question["owner"], loader["interface"], loader["concretePool"]
    require(digest(class_archive) == binding["returnClassesSha256"]
            and digest(observation) == binding["loaderObservationSha256"], "different return class or JVM evidence")
    try:
        with ZipFile(BytesIO(class_archive)) as archive:
            names = (owner, target, pool)
            require(len(archive.infolist()) == len(names) and set(archive.namelist()) == {n + ".class" for n in names},
                    "different returned-class archive entries")
            classes = {n: archive.read(n + ".class") for n in names}
    except BadZipFile as exc:
        raise Problem("unreadable returned-class archive") from exc
    task, = (t for t in handoff["tasks"] if t["task"] == question["roles"]["checker"])
    fixed, = (o["contents"] for o in task["outputs"] if o["contents"]["revision"] == question["revisions"]["fix"])
    jar, = (j for j in fixed["jars"] if j["sha256"] == binding["launchOrder"]["fix"][0]["sha256"])
    require(digest(classes[owner]) == binding["classSha256"]["fix"]
            and all(digest(classes[n]) == jar["members"][n + ".class"] for n in (owner, target))
            and all(runtime_jar.this_class(classes[n]) == n for n in names)
            and runtime_jar.class_flags(classes[target]) & 0x0200 and target in runtime_jar.interfaces(classes[pool]),
            "the original class hierarchy does not bind the narrowed return")
    expected = [f"{label}={n.replace('/', '.')} {digest(classes[n])}"
                for label, n in zip(("receiver", "returnType", "poolClass"), names)]
    expected += ["returnA=A(r,false)", "returnB=B(r,false)", "loader=" + loader["appLoader"],
                 "distinct=true", "empty=silent"]
    require(observation.decode().splitlines() == expected, "the original JVM return, loader or class identity differs")
    release, link = question["release"], question["link"]
    sites = [frame_transfer.instruction(classes[owner], method["method"], method["descriptor"], method[name])
             for method, name in ((release, "exchange"), (release, "store"), (release, "exit"), (link, "cas"), (link, "exit"))]
    require([json.loads(json.dumps(asdict(s))) for s in sites] == binding["classInstructions"]
            and sites[0].member == (frame_transfer.VH, "getAndSet", frame_transfer.EXCHANGE_ARGS + "L" + target + ";")
            and sites[0].following == sites[1].pc, "the original exchange or its narrowed return descriptor differs")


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
    exchange_entry = question["schema"] == EXCHANGE_PROFILE
    require(exchange_entry or question["schema"] == PROFILE, "unsupported registered frame-transfer question")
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
    require(packet["schema"] == ("conditional-frame-transfer/v2" if exchange_entry else "conditional-frame-transfer/v1")
            and packet["job"] == job and packet["sourceCommit"] == source and packet["revisions"] == review["revisions"] == question["revisions"]
            and packet["status"] == evidence.get("status") == "established" and evidence.get("receipt") == rel == claim["sides"]["fix"]["receipt"]
            and packet["scope"] == evidence.get("scope") == (EXCHANGE_SCOPE if exchange_entry else SCOPE)
            and packet["open"] == question["exclusions"]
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
            and question["poolIdentity"] == ["same", "distinct"]
            and packet["entry"] == question["entry"], "the conditional case partition or entry changed")
    if exchange_entry:
        require(question["scope"] == EXCHANGE_SCOPE and question["initialSlot"] == ["empty", "occupied A"]
                and question["selectedInstallation"] == ["initial when occupied", "peer if installed"]
                and question["orders"] == registered["orders"] == [["E", "S", "C"], ["E", "C", "S"], ["C", "E", "S"]]
                and question["entryConditions"] == registered["entryConditions"]
                and question["outcomes"] == registered["outcomes"] and question["falsifiers"] == registered["requiredControls"]
                and len(question["independentControls"]) >= 2 and reg["executor"] in question["proofInputs"]
                and all(question["loader"][k] in question["proofInputs"] for k in ("observer", "fixture")),
                "the registered exchange domain, controls or type evidence differ")
        commands = [step["run"].split() for step in receipt["job"]["spec"]["steps"] if step.get("phase") == "proof"]
        require(any(len(argv) == 3 and argv[0] == "python3" and argv[1] in inputs
                    and Path(argv[1]).is_relative_to(folder(pair)) and argv[2] == packet["questionSha256"]
                    for argv in commands), "the collector did not run the bound exchange checker")
        old = reg["finiteCallerEvidence"]
        previous = json.loads(pinned(old["execution"]))
        require(packet["historical"] == output("execution.json")["historicalMeasurements"]
                and packet["historical"]["job"] == previous["job"] and previous["revisions"] == review["revisions"]
                and packet["historical"]["observations"] == old["observations"]
                and packet["historical"]["changePlan"] == old["pairedComparisons"]
                and digest(collected.output(str(base / "observations.json"))) == old["observations"]["sha256"]
                and digest(collected.output(str(base / "change-plan/result.json"))) == old["pairedComparisons"]["sha256"],
                "the finite caller comparison differs from its registered first measurement")
    else:
        require(question["selectedInstallation"] == ["detached", "fresh"], "the selected installations changed")
    previous_sites = json.loads(pinned(reg["deployment"]["instructionSites"]))
    for side, expected in reg["deployment"]["classSha256"].items():
        require(previous_sites["sides"][side]["classSha256"] == expected
                and previous_sites["sides"][side]["revision"] == review["revisions"][side], "wrong original class identity")
    require(packet["bindingsSha256"] == digest(collected.output(str(base / "original-bindings.json")))
            and binding["classSha256"] == reg["deployment"]["classSha256"] and binding["launchOrder"] == reg["deployment"]["launchOrder"]
            and binding["jdk"] == load(directory / "handoff.json")["jdk"], "wrong original deployment")
    check_accessors(binding, reg["deployment"], question, pinned)
    if exchange_entry:
        require(question["originalBindings"] == reg["originalBindings"] == registered["originalClass"]["accessorBindings"],
                "different predecessor accessor evidence")
        prior = json.loads(pinned(question["originalBindings"]))
        require(all(binding[k] == prior[k] for k in ("classSha256", "launchOrder", "bootstrapSha256", "jvmCoordinates")),
                "the repaired runtime differs from the original qualified binding")
        for mode in ("compareAndSet", "getAndSet"):
            require(all(binding["accessors"][mode][k] == v for k, v in prior["accessors"][mode].items()),
                    "the JDK accessor differs from its qualified original instruction")
        check_return_type(question, binding, load(directory / "handoff.json"),
                          collected.output(str(base / "return-classes.zip")), collected.output(str(base / "jvm-return-types.txt")))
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
    checker = check_exchange_cases if exchange_entry else check_marked_cases
    counts = checker(packet, pinned(packet["modelStates"]).decode(), question, cover)
    result = {"claim": claim["id"], "status": "established", "scope": packet["scope"], "entry": packet["entry"],
            "implementationSides": ["fix"], "job": job, "sourceCommit": source, "collectorSha256": row["receiptSha256"],
            "receipt": rel, "receiptSha256": digest(collected.output(str(base / "frame-transfer.json"))),
            "bindings": str(Path("runs", job, "original-bindings.json")), "bindingsSha256": packet["bindingsSha256"],
            "coverage": counts, "unchangedControls": question["independentControls"], "firstOutside": packet["firstOutside"],
            "publicEntry": {"status": "open", "receipt": os.path.relpath(root / reg["wholeCallerStop"]["path"], directory),
                            "firstOperation": first_operation},
            "wholeCaller": "open", "javaScheduleDenominator": None}
    if exchange_entry:
        result.update(profile=EXCHANGE_PROFILE, returnTypeEvidence=str(Path("runs", job, "jvm-return-types.txt")),
                      returnClasses=str(Path("runs", job, "return-classes.zip")), entryConditions=question["entryConditions"],
                      remainingPremises=question["exclusions"], callerProjections=question["outcomes"],
                      projectionOrder=question["continuation"])
    return result


def attach(root, pair, review, view):
    """Attach this registered conditional evidence independently of the strict public-caller count."""
    directory = root / folder(pair)
    plan = load(directory / "plan.json")
    config = plan.get("route", {}).get("frameQuestion")
    if not config:
        return
    question = load(within(directory, config))
    if question.get("schema") in (CALLBACK_PROFILE, PUBLIC_RELEASE_PROFILE):
        if question["schema"] == PUBLIC_RELEASE_PROFILE:
            from project_exchange_entry import attach as attach_two_releases
        else:
            from project_callback_entry import attach as attach_two_releases
        try:
            attach_two_releases(root, pair, review, view, question, within(directory, config))
        except (KeyError, IndexError, TypeError, StopIteration, BadZipFile, OSError) as exc:
            raise Problem(f"incomplete collected callback-entry proof: {exc}") from exc
        return
    if question.get("schema") not in (PROFILE, EXCHANGE_PROFILE):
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
    if result.get("profile") == PUBLIC_RELEASE_PROFILE:
        from project_exchange_entry import render as render_public_release
        return render_public_release(result)
    if result.get("profile") == CALLBACK_PROFILE:
        from project_callback_entry import render as render_callback
        return render_callback(result)
    coverage = result["coverage"]
    if result.get("profile") == EXCHANGE_PROFILE:
        lines = [
            f"## Which installation the repaired exchange returns · {result['claim']}", "",
            "With A already linked, an exchange that goes first saves that installation of A. A later successful "
            "link creates a fresh installation even if it uses A again. If the peer tries first, its CAS fails and "
            "the release takes the original A. With an empty slot, the release takes the peer's installation exactly "
            "when the peer acts first. The release stores the returned reference and its installation in local 1. "
            f"[Collected proof]({result['receipt']})", "",
            result["entry"], "",
            f"The {coverage['initialCases']} initial cases covered all {coverage['completeOrders']} complete orders, "
            f"{coverage['prefixes']} prefixes and {coverage['labelledEdges']} actor-labelled edges. Selecting installation "
            f"origins gave {coverage['markedPrefixes']} marked prefixes. The checker rejected all "
            f"{coverage['rejectedOmittedEdges']} omitted peer-first edges and both same-reference mark substitutions. "
            f"[Original instructions]({result['bindings']})", "",
            "The original JVM resolved RecyclerPool in the receiver's defining loader, accepted both recording pools "
            "and returned the identical recycler once to each. An empty release produced no callback. "
            f"[Loader and caller observations]({result['returnTypeEvidence']}) · [Bound class files]({result['returnClasses']})", "",
            "The table gives the compiled endpoints and the predicted callbacks if the peer finishes, the release "
            "finishes, and the peer then drains the recycler. P is the peer's proposed pool. The marks i and j "
            "name separate successful links even when P is A.", "",
            "| Initial slot | First operation | Peer CAS | Release local 1 | Final slot | Predicted release / drain |",
            "|---|---|---|---|---|---|",
        ]
        for row in result["callerProjections"]:
            first = "exchange" if row["firstAtomic"] == "E" else "peer CAS"
            lines.append(f"| {row['initial']} | {first} | {str(row['peer']).lower()} | {row['local1']} | "
                         f"{row['slot']} | {row['release']} / {row['drain']} |")
        return [*lines, "", "The first instructions beyond the proof are the release's load of local 1 at PC 16 and "
                "the peer's branch at PC 21. Initialization, safe publication, callback entry and return, reentry "
                "and weak-memory behavior remain open for the public caller. Its Java schedule count is unknown. "
                f"{result['publicEntry']['firstOperation']} [First public-entry stop]({result['publicEntry']['receipt']})", ""]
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
