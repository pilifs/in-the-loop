"""Read the qualified two-frame result through the collector and preserve its conditional scope."""
from collections import Counter
from itertools import product
import json
import os
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path[:0] = [str(Path.cwd() / "llm-dlc/tools"), str(Path.cwd() / "lib/python")]
from project_evidence import JobOutput, digest, job_setup, load, within, write
from project_pr import Problem, folder
from project_protocol import scalar_states
from slot_permission import ACTIONS, State


def require(condition, reason):
    if not condition:
        raise Problem(reason)


def check_marked_cases(packet, dump, question, cover):
    """Read all actor labels, marks, model projections and deliberate refusals from the collected bytes."""
    graph = {(r["previous"], r["action"]): State(*(r[k] for k in State._fields))
             for r in scalar_states(dump) if r["action"] >= 0}
    require(cover["profile"] == "one-slot-permission/v1" and cover["implementationSides"] == []
            and len(graph) == cover["enabledTransitions"], "incomplete registered permission relation")
    roles = ("left", "right")
    cases = {(c["releaser"], c["replacement"]): c for c in packet["cases"]}
    require(len(cases) == len(packet["cases"]) == 4 and set(cases) == set(product(roles, ("A", "B"))),
            "missing or repeated releaser or pool identity")
    for (role, pool), case in cases.items():
        release = roles.index(role)
        peer = 1 - release
        paths = ((), (release,), (peer,), (release, peer), (peer, release))
        projections = {r["selected"]: r for r in case["permissionChecks"]}
        require(set(projections) == {"detached", "fresh"} and len(case["permissionChecks"]) == 2,
                "both installations must be selected separately")
        rows = {tuple(r["path"]): r for r in case["frames"]}
        require(set(rows) == set(paths) and len(case["frames"]) == 5, "missing or extra actor-labelled prefix")
        for selected, projection in projections.items():
            seen = {tuple(r["path"]): r for r in projection["prefixes"]}
            require(set(seen) == set(paths) and len(projection["prefixes"]) == 5, "incomplete marked prefix record")
            for path in paths:
                stored, linked = release in path, peer in path
                row = rows[path]
                pcs = [None, None]
                pcs[release] = question["release"]["exit" if stored else "store"]
                pcs[peer] = question["link"]["exit" if linked else "cas"]
                require(row["pcs"] == pcs and row["enabled"] == [actor for actor in range(2) if actor not in path],
                        f"wrong PCs or enabled labels at {role}/{pool}/{path}")
                require(row["pendingLocation"] == ("local 1" if stored else "stack top")
                        and row["pending"] == {"identity": "A", "installation": "detached"}
                        and row["cell"] == ({"identity": pool, "installation": "fresh"} if linked else None)
                        and row["peerResult"] == (1 if linked else None), f"wrong ownership or result at {role}/{pool}/{path}")
                local = -1 if selected == "detached" else 1
                cell = (1 if pool == "A" else 2) * (-1 if selected == "fresh" else 1) if linked else 0
                state = State(cell, local if release == 0 else 0, local if release == 1 else 0,
                              False, False, selected == "detached" or linked, 0)
                require(state.conserved() and seen[path]["abstractState"] == state.number(), "wrong marked abstract state")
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
                require((seen[path]["event"], seen[path]["label"]) == (event, label), "wrong abstract edge label")
        faults = {"missing-peer": f"missing enabled actor {peer} at prefix ()"}
        if pool == "A":
            faults["same-pool-mark"] = (f"prefix {(peer, release)}: actor {release} "
                                        "locals[1].installation: expected detached, found fresh")
        require(case["rejectedControls"] == faults, "missing or different first refusal in a fault control")
    return {"releaserAndPoolCases": 4, "selectedInstallationCases": 8, "completeMarkedOrders": 16,
            "markedPrefixes": 40, "labelledMarkedEdges": 32, "rejectedMarkSubstitutions": 2, "rejectedOmittedEdges": 4}


def readback(root, pair, review, job, location):
    directory = root / folder(pair)
    plan = load(directory / "plan.json")
    qfile = within(directory, plan["route"]["frameQuestion"])
    question = load(qfile)
    row = next(r for r in review["attempts"] if r["job"] == job)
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
    for path in (qfile, directory / "plan.json", directory / "handoff.json"):
        require(job_setup.shown(source, str(path.relative_to(root))) == path.read_bytes(),
                "the collector's source has another frame question, plan or handoff")
    require(question["proofInputs"], "missing registered frame-transfer implementation")
    for input_ in question["proofInputs"]:
        original = job_setup.shown(source, input_["path"])
        require(original is not None and digest(original) == input_["sha256"], "unbound frame-transfer checker input")
    packet = output("frame-transfer.json")
    binding = output("original-bindings.json")
    rel = str(Path("runs", job, "frame-transfer.json"))
    claim = next(c for c in review["claims"] if c["id"] == question["question"])
    evidence = claim["sides"]["fix"].get("conditionalTransfer", {})
    require(question["schema"] == "compiled-pool-link-transfer/v1" and packet["schema"] == "conditional-frame-transfer/v1"
            and packet["job"] == job and packet["sourceCommit"] == source and packet["revisions"] == review["revisions"] == question["revisions"]
            and packet["status"] == evidence.get("status") == "established" and evidence.get("receipt") == rel
            and packet["claim"] == claim["id"] and claim["subjectId"] == question["subject"]
            and packet["questionSha256"] == digest(qfile.read_bytes())
            and packet["planSha256"] == review["planSha256"] == question["plan"]["sha256"]
            and packet["implementationSides"] == ["fix"] and packet["callerWideProof"] is False
            and packet["arbitraryJavaScheduleCount"] is None, "frame result does not bind the conditional registration")
    reg = plan["registration"]
    require(question["implementationSides"] == ["fix"] and question["rolesToExchange"] == ["left", "right"]
            and question["poolIdentity"] == ["same", "distinct"] and question["selectedInstallation"] == ["detached", "fresh"]
            and packet["entry"] == question["entry"], "the conditional case partition or entry changed")
    previous_sites = json.loads(pinned(reg["deployment"]["instructionSites"]))
    for side, expected in reg["deployment"]["classSha256"].items():
        require(previous_sites["sides"][side]["classSha256"] == expected
                and previous_sites["sides"][side]["revision"] == review["revisions"][side], "wrong original class identity")
    require(packet["bindingsSha256"] == digest(collected.output(str(base / "original-bindings.json")))
            and binding["classSha256"] == reg["deployment"]["classSha256"] and binding["launchOrder"] == reg["deployment"]["launchOrder"]
            and binding["jdk"] == load(directory / "handoff.json")["jdk"], "wrong original deployment")
    sites = {(s["method"], s["descriptor"], s["pc"]): s for s in binding["classInstructions"]}
    spec_store, spec_cas = question["release"], question["link"]
    store = sites[spec_store["method"], spec_store["descriptor"], spec_store["store"]]
    cas = sites[spec_cas["method"], spec_cas["descriptor"], spec_cas["cas"]]
    require(store["owner"] == cas["owner"] == question["owner"] and store["opcode"] == 0x4c
            and (store["following"], cas["following"]) == (spec_store["exit"], spec_cas["exit"])
            and cas["opcode"] == 0xb6 and cas["member"] ==
            ["java/lang/invoke/VarHandle", "compareAndSet", "([Ljava/lang/Object;ILjava/lang/Object;Ljava/lang/Object;)Z"],
            "wrong compiled store or installing CAS")
    require(packet["modelStates"] == reg["abstractModel"]["states"] and packet["model"] == reg["abstractModel"]["result"]
            and packet["firstPublicEntryStop"] == reg["wholeCallerStop"],
            "different permission model or public entry blocker")
    first_operation = json.loads(pinned(packet["firstPublicEntryStop"]))["firstOperation"]
    require(isinstance(first_operation, str) and first_operation, "missing first public-entry operation")
    for ident in question["independentControls"]:
        control = next(c for c in review["claims"] if c["id"] == ident)
        require(control["paired"]["status"] == "established" and control["expected"]["parent"] == control["expected"]["fix"]
                and all(s["conclusion"] == "matched" for s in control["sides"].values()), "unchanged control is open: " + ident)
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
    if question.get("schema") != "compiled-pool-link-transfer/v1":
        raise Problem("unsupported registered frame-transfer question")
    claim = next(c for c in review["claims"] if c["id"] == question["question"])
    observed = claim["sides"]["fix"]
    if not (summary := observed.get("conditionalTransfer")):
        return
    receipt = Path(summary["receipt"]).parts
    require(len(receipt) == 3 and receipt[0] == "runs" and receipt[2] == "frame-transfer.json",
            "conditional evidence is outside its own run")
    job = receipt[1]
    states = {r["id"]: r.get("result") for r in view["jobs"]}
    result = readback(root, pair, review, job, states.get(job))
    review["conditionalFrameTransfer"] = result
    observed.update(kind="conditional compiled-step proof", conclusion="established", publicEntry=result["publicEntry"])
    observed.pop("blocker", None)
    claim["sides"]["parent"]["conclusion"] = "outside the registered local domain"
    qualified = next(q for q in review["qualifiedQuestions"] if q["id"] == claim["id"])
    qualified.update(verdict="established", expectedRelation="conditional preservation on fix",
                     evidenceClass="conditional compiled-step proof", firstOperation=None, publicEntry=result["publicEntry"])
    qualified["sides"]["fix"].update(outcome="established", receipt=result["receipt"])
    qualified["sides"]["parent"]["outcome"] = claim["sides"]["parent"]["conclusion"]
    review["evidenceClasses"] = dict(Counter(q["evidenceClass"] for q in review["qualifiedQuestions"]))
    review["metrics"]["sideConclusions"] = dict(Counter(s["kind"] for c in review["claims"] for s in c["sides"].values()))
    review["limitation"] = (f"The repaired class preserves the detached installation across both orders of the local store and peer "
                            f"link from the registered two-frame entry. [Conditional proof]({result['receipt']}) · "
                            f"[Open public-entry obligation]({result['publicEntry']['receipt']})")


if __name__ == "__main__":
    directory = Path(__file__).resolve().parent
    root = Path.cwd()
    pair = load(directory / "comparison.json")
    review = load(directory / "review.json")
    job = next(r["job"] for r in reversed(review["attempts"]) if r.get("status") == "passed")
    location = next(r.get("result") for r in job_setup.queue_view()["jobs"] if r["id"] == job)
    attach(root, pair, review, {"jobs": [{"id": job, "result": location}]})
    result = review["conditionalFrameTransfer"]
    write(directory / "frame-readback.json", result)
    print(result["claim"], result["status"], result["coverage"])
