"""Independently qualify a two-release interval from an atomic exchange through typed callback entry."""
from collections import Counter, defaultdict
from dataclasses import asdict
from io import BytesIO
import gzip
import json
from math import comb
import os
from pathlib import Path
from zipfile import ZipFile

from project_evidence import JobOutput, digest, job_setup, load, within
from project_pr import Problem, folder
from frame_evidence import CALLBACK_PROFILE as PROFILE, permission_graph, require, unchanged_controls
from project_protocol import slot_permission

ACTIONS, State = slot_permission.ACTIONS, slot_permission.State

ACTORS = "LR"
ROOT_NODE = ("-", 0, 0, "")
INITIAL_SLOTS = {"occupied": ["A", "B"], "empty": ["empty"]}


def coverage_for_question(result, question):
    """Select the registered part of a shared receipt, including its independent control."""
    part = result["byClaim"].get(question["id"])
    if (result.get("profile") != PROFILE or not isinstance(part, dict) or part != question.get("conditionalCoverage")
            or not part.get("control") or part["control"] != question.get("control") or part.get("receipt") != result["receipt"]):
        return None
    for kind, slots in INITIAL_SLOTS.items():
        if part.get("initialSlots") == slots and question["conditionalScope"] == f"{result['scope']}, {kind} slot":
            return part
    return None


def identity(node):
    return "/".join(map(str, node))


def private_frames(n, pool):
    """A closed equation for all active and suspended frames after n original instructions."""
    ref = f"{pool}@i" if pool else None
    local = ["r", ref if n >= 2 else None]
    caller = [[12, ["handle", "elements", 32, None]], [15, [ref]], [16, []], [17, [ref]]]
    if pool is None:
        caller.append([27, []])
    else:
        caller.extend([[20, []], [21, [ref]], [22, [ref, "r"]]])
    if n < len(caller):
        pc, stack = caller[n]
        return [["release", pc, local, stack]]
    if pool is None and n == 5:
        return []
    if pool is None or not 7 <= n <= 11:
        raise Problem(f"unregistered private frame progress {n}")
    bridge_locals = [ref, "r"]
    bridge = [(0, []), (1, [ref]), (2, [ref, "r"]), (5, [ref, "r"]), (8, [])]
    pc, stack = bridge[n - 7]
    result = [["release", 27, local, []], ["bridge", pc, bridge_locals, stack]]
    if n == 11:
        result.append(["typed", 0, bridge_locals, []])
    return result


def observation(initial, node):
    first, left, right, order = node
    pools = [initial if first == a else None for a in ACTORS]
    limits = [11 if p else 5 for p in pools]
    finished = {a for a, n, limit in zip(ACTORS, (left, right), limits) if n == limit}
    require(len(order) == len(finished) and set(order) == finished, "wrong endpoint order")
    events = [[a, "typed", initial, "i", "r"] if pools[ACTORS.index(a)] else [a, "return"] for a in order]
    frames = [private_frames(n, p) for n, p in zip((left, right), pools)]
    state = {"slot": initial + "@i" if initial and first == "-" else None, "frames": frames, "events": events}
    number = {None: 0, "A": -1, "B": -2}[initial]
    typed = [a for a in order if a == first and initial]
    model = State(number if first == "-" else 0, number if first == "L" else 0,
                  number if first == "R" else 0, "L" in typed, "R" in typed, bool(initial), len(typed))
    require(model.conserved(), "installation conservation failed")
    return state, model


def enabled(initial, node):
    first, left, right, order = node
    for i, label in enumerate(ACTORS):
        winner = label if first == "-" else first
        limit = 11 if initial and winner == label else 5
        counts = [left, right]
        if counts[i] == limit:
            continue
        counts[i] += 1
        next_order = order + label if counts[i] == limit else order
        yield label, (winner, *counts, next_order)


def account(initial, rows, graph):
    """Count all concrete labelled paths by depth, matching states before merging their multiplicities."""
    if initial:
        selected = ACTIONS.index("select link " + initial)
        require(graph.get((State().number(), selected)) == observation(initial, ROOT_NODE)[1],
                "initial marked cell lacks its collected installation predecessor")
    path_counts = {ROOT_NODE: 1}
    visited, model_states, model_edges = set(), set(), set()
    completed = Counter()
    prefixes = edges = 0
    while path_counts:
        later = defaultdict(int)
        for node, ways in path_counts.items():
            key = identity(node)
            expected, before = observation(initial, node)
            require(key in rows and json.dumps(rows[key]["state"], sort_keys=True) == json.dumps(expected, sort_keys=True),
                    f"wrong frame, slot or typed event at {key}")
            visited.add(key)
            model_states.add(before.number())
            successors = dict(enabled(initial, node))
            require(rows[key]["next"] == {a: identity(n) for a, n in successors.items()},
                    f"missing or extra enabled labelled successor at {key}")
            prefixes += ways
            edges += ways * len(successors)
            if not successors:
                completed[node[0] + "/" + node[3]] += ways
            for label, destination in successors.items():
                actor = ACTORS.index(label)
                after = observation(initial, destination)[1]
                progress = node[1 + actor]
                event = "exchange" if progress == 0 else "enter callback" if after.entries > before.entries else None
                if event:
                    action = actor * len(ACTIONS) + ACTIONS.index(event)
                    require(graph.get((before.number(), action)) == after, f"missing collected {label} {event} at {key}")
                    model_edges.add((before.number(), action, after.number()))
                else:
                    require(before == after, f"private step changed the permission state at {key}")
                later[destination] += ways
        path_counts = later
    require(visited == set(rows), "unreachable or missing concrete states")
    require(set(completed) == {"L/LR", "L/RL", "R/LR", "R/RL"}, "missing endpoint order for a first exchanger")
    # Fix the first exchange and the last endpoint. The remaining private instructions retain their order.
    leader_steps, peer_steps = (11 if initial else 5), 5
    for leader, other in (("L", "R"), ("R", "L")):
        middle = leader_steps + peer_steps - 2
        require(completed[f"{leader}/{leader}{other}"] == comb(middle, leader_steps - 1)
                and completed[f"{leader}/{other}{leader}"] == comb(middle, leader_steps - 2),
                "endpoint multiplicities differ from the two instruction lengths")
    summary = {"statesWithHistory": len(visited), "edgesBetweenStates": sum(len(r["next"]) for r in rows.values()),
               "prefixes": prefixes, "labelledPrefixEdges": edges, "completePaths": sum(completed.values()),
               "firstExchangeAndEndpointOrder": dict(sorted(completed.items()))}
    return summary, model_states, model_edges


def coverage(cases, graph):
    require(set(cases) == {"A", "B", "empty"}, "need both distinct recording pools and the empty case")
    states, edges, parts = set(), set(), {}
    for name, rows in cases.items():
        parts[name], ss, ee = account(None if name == "empty" else name, rows, graph)
        states.update(ss)
        edges.update(ee)
        parts[name]["projectedStates"] = len(ss)
        parts[name]["projectedEdges"] = len(ee)
    return {"cases": parts, "completePaths": sum(c["completePaths"] for c in parts.values()),
            "prefixes": sum(c["prefixes"] for c in parts.values()),
            "labelledPrefixEdges": sum(c["labelledPrefixEdges"] for c in parts.values()),
            "projectedStates": len(states), "projectedEdges": len(edges), "modelStates": 160, "modelEdges": len(graph)}


def check_binding(classes, stdout, q, handoff, predecessor):
    from targets import callback_entry, frame_transfer as frame
    from targets import runtime_jar
    names = [q[k] for k in ("owner", "interface", "implementation", "argument")]
    expected = q["domain"]["classesInFix"]
    require(set(classes) == set(names) and {n + ".class": digest(data) for n, data in classes.items()} == expected,
            "the four deployed class bytes differ from their registered digests")
    task, = (t for t in handoff["tasks"] if t["task"] == q["roles"]["checker"])
    fixed, = (x["contents"] for x in task["outputs"] if x["contents"]["revision"] == q["revisions"]["fix"])
    jar, = (a for a in fixed["jars"] if a["sha256"] == predecessor["launchOrder"]["fix"][0]["sha256"])
    for n in (q["owner"], q["interface"], q["argument"]):
        require(jar["members"][n + ".class"] == expected[n + ".class"], "class outside original fixed JAR")
    lines = [n + " " + expected[n + ".class"] for n in names]
    lines += ["loader=app jdk.internal.loader.ClassLoaders$AppClassLoader", "empty=silent",
              "typed=A(r,false)", "typed=B(r,false)"]
    require(stdout.decode().splitlines() == lines, "defining loader, identities or serial JVM control differs")
    api = {k: q[k] for k in ("owner", "interface", "implementation", "argument", "method", "descriptor", "callback")}
    bound = callback_entry.bind(classes, **api, entry=q["guardPC"], saved_local=q["savedLocal"])
    data = classes[q["owner"]]
    sites = [frame.instruction(data, q["method"], q["descriptor"], n) for n in (12, 15)]
    require(q["snapshot"] == [12, 15, 16, 17, 20, 21, 22, 27] and q["bridge"] == [0, 1, 2, 5]
            and q["initialPC"] == 12 and q["storePC"] == 15 and q["guardPC"] == 16 and q["savedLocal"] == 1
            and list(bound.call_path) == q["snapshot"][2:-1] and list(bound.null_path) == [16, 17, 27]
            and list(bound.bridge_path) == q["bridge"] and bound.target[0] == q["implementation"]
            and frame.instruction(classes[q["implementation"]], *bound.bridge[1:], 5).following == 8
            and runtime_jar.method_flags(classes[q["implementation"]], *bound.bridge[1:]) & 0x1000
            and sites[0].member == (frame.VH, "getAndSet", frame.EXCHANGE_ARGS + "L" + q["interface"] + ";")
            and (sites[0].following, sites[1].opcode, sites[1].following) == (15, 0x4c, 16)
            and json.loads(json.dumps([asdict(s) for s in sites])) == predecessor["classInstructions"][:2]
            and (q["arrayIndex"], q["arrayLength"]) == (32, 73)
            and predecessor["jvmCoordinates"]["length"] == "73" and predecessor["jvmCoordinates"]["index"] == "32",
            "the collected original invocation, loaded guard or enrolled bridge differs")
    return json.loads(json.dumps(asdict(bound)))


def corruptions(cases, graph):
    """Exercise rejected relations, including equal-count owner, actor, argument and mark substitutions."""
    from copy import deepcopy
    failures = {}
    for name, initial, at, mode in (
        ("missing-peer-first", "A", "-/0/0/", "remove-R"),
        ("missing-empty-peer-first", "empty", "-/0/0/", "remove-R"),
        ("peer-disabled-at-typed-entry", "B", "L/11/0/L", "remove-R"),
        ("duplicate-entry", "A", "L/11/0/L", "append"),
        ("missing-entry", "A", "L/11/0/L", "drop"),
        ("wrong-receiver", "A", "L/11/0/L", "pool"),
        ("wrong-recycler", "A", "L/11/0/L", "argument"),
        ("wrong-installation", "A", "L/11/0/L", "installation"),
        ("wrong-actor", "A", "L/11/0/L", "actor"),
        ("entry-at-bridge", "A", "L/7/0/", "early"),
    ):
        rows = cases[initial].copy()
        row = rows[at] = deepcopy(rows[at])
        events = row["state"]["events"]
        if mode == "remove-R":
            del row["next"]["R"]
        elif mode == "append":
            events.append(events[0].copy())
        elif mode == "drop":
            events.clear()
        elif mode == "early":
            events.append(["L", "typed", "A", "i", "r"])
        else:
            index, value = {"pool": (2, "B"), "argument": (4, "s"), "installation": (3, "j"),
                            "actor": (0, "R")}[mode]
            events[0][index] = value
        try:
            account(None if initial == "empty" else initial, rows, graph)
        except Problem as exc:
            failures[name] = str(exc)
        else:
            raise Problem(f"accepted negative control {name}")
    return failures


def attach(root, pair, review, view, q, qfile):
    recognized = list(q["claims"].values())
    claims = {row["id"]: row for row in review["claims"] if row["id"] in recognized}
    require(set(q["claims"]) == set(INITIAL_SLOTS) and len(claims) == 2 and set(claims) == set(recognized),
            "missing occupied or empty registration")
    records = [c["sides"]["fix"].get("conditionalTransfer") for c in claims.values()]
    if not any(records):
        return
    require(all(records) and records[0] == records[1], "the two cases need the same original collector")
    receipt_path = Path(records[0]["receipt"])
    require(len(receipt_path.parts) == 3 and receipt_path.parts[0] == "runs" and receipt_path.name == "callback-entry.json",
            "callback evidence is outside its own run")
    job = receipt_path.parts[1]
    attempt, = (a for a in review["attempts"] if a["job"] == job)
    location = next(j.get("result") for j in view["jobs"] if j["id"] == job)
    require(location and location.get("where") not in ("staged", "staged-elsewhere"), "collect the callback job first")
    collected = JobOutput(root, job, location)
    receipt = collected.receipt
    source = receipt["sourceCommit"]
    require(attempt["receiptSha256"] == digest(collected.raw) and attempt["sourceCommit"] == source
            and attempt["status"] == receipt["status"] == "passed" and receipt["fulfillment"]["state"] == "fulfilled"
            and receipt["job"]["spec"]["case"] == pair["entry"], "unfulfilled or foreign callback job")
    case = folder(pair)
    base = case / receipt_path.parent

    def output(name):
        return collected.output(str(base / name))

    def pinned(ref):
        raw = within(root, ref["path"]).read_bytes()
        require(digest(raw) == ref["sha256"], "different registered input " + ref["path"])
        return raw

    def source_file(path):
        raw = (root / path).read_bytes()
        require(job_setup.shown(source, str(path)) == raw, "registration differs at the job source: " + str(path))
        return raw

    source_file(qfile.relative_to(root))
    for name in ("plan", "handoff"):
        require(q[name]["path"] == str(case / (name + ".json")) and
                source_file(case / (name + ".json")) == pinned(q[name]), "different registered " + name)
    plan, handoff = (json.loads(pinned(q[k])) for k in ("plan", "handoff"))
    reg = plan["registration"]
    require(q["revisions"] == plan["revisions"] == review["revisions"] == handoff["revisions"]
            and q["domain"] == reg["twoReleaseEntry"] and q["domain"]["claimIds"] == recognized
            and q["domain"]["initialSlot"] == ["A(i)", "B(i)", "empty"]
            and q["domain"]["actors"] == q["domain"]["firstExchange"] == ["L", "R"]
            and q["roles"] == {r: e["task"] for r, e in plan["environments"].items()}
            and q["publicEntry"] == reg["wholeCallerStop"], "different claim domain, model or public-entry stop")
    inputs = {f["path"]: f for f in q["frozen"].values()}
    require(set(inputs) == {"examples/tools/targets/frame_transfer.py", "examples/tools/targets/callback_entry.py"},
            "missing frozen original instruction executor")
    for ref in inputs.values():
        require(ref in reg["repairedView"]["assets"] and source_file(Path(ref["path"])) == pinned(ref),
                "different frozen instruction executor")
    evidence = json.loads(output(receipt_path.name))
    require(evidence["schema"] == PROFILE and evidence["job"] == job and evidence["sourceCommit"] == source
            and evidence["questionSha256"] == digest(qfile.read_bytes())
            and evidence["planSha256"] == q["plan"]["sha256"] == review["planSha256"]
            and evidence["entry"] == q["domain"]["entry"] and evidence["implementationSides"] == ["fix"]
            and evidence["revisions"] == q["revisions"] and evidence["scope"] == q["scope"] == records[0]["scope"]
            and evidence["publicEntry"] == q["publicEntry"] and evidence["wholeCaller"] == "open"
            and evidence["javaScheduleDenominator"] is None and evidence["claims"] == q["claims"]
            and evidence["subject"] == q["subject"] and evidence["model"] == q["model"]
            and evidence["unchangedControls"] == q["independentControls"] and records[0]["status"] == "established",
            "callback result belongs to a different scope or attempt")
    steps = [step["run"].split() for step in receipt["job"]["spec"]["steps"] if step.get("phase") == "proof"]
    require(["python3", str(case / "public/adapter/typed_returns.py"), evidence["workKey"],
             evidence["questionSha256"]] in steps, "the original job did not run the registered callback check")
    old = q["previous"]
    old_packet = json.loads(pinned(old["qualification"]))
    old_binding = json.loads(pinned(old["bindings"]))
    require(old["qualification"] == reg["predecessor"]["result"] and old_packet["claim"] == "q9"
            and old_packet["status"] == "established" and old_packet["revisions"] == q["revisions"]
            and old_packet["bindingsSha256"] == old["bindings"]["sha256"]
            and old_binding["returnClassesSha256"] == old["classes"]["sha256"]
            and old_binding["loaderObservationSha256"] == old["loader"]["sha256"]
            and old_binding["jdk"] == handoff["jdk"], "different qualified exchange or defining deployment")
    require(set(evidence["sha256"]) == {"callback-classes.zip", "callback-prefixes.json.gz", "callback-loader.txt"}
            and all(digest(output(n)) == sha for n, sha in evidence["sha256"].items()), "callback output bytes differ")
    with ZipFile(BytesIO(output("callback-classes.zip"))) as archive:
        require(len(archive.infolist()) == 4 and set(archive.namelist()) == set(q["domain"]["classesInFix"]),
                "wrong callback archive membership")
        classes = {n[:-6]: archive.read(n) for n in archive.namelist()}
    with ZipFile(BytesIO(pinned(old["classes"]))) as archive:
        require(len(archive.infolist()) == 3 and set(archive.namelist()) ==
                {q[k] + ".class" for k in ("owner", "interface", "implementation")} and
                all(archive.read(n) == classes[n[:-6]] for n in archive.namelist()), "three-class predecessor differs")
    require(evidence["binding"] == check_binding(classes, output("callback-loader.txt"), q, handoff, old_binding),
            "wrong compiled path, bridge or typed target")
    model = q["model"]
    cover = json.loads(pinned(model["result"]))["exploration"]["successorCover"]
    require(cover == json.loads(pinned(model["cover"]))["successorCover"] and cover["semanticStates"] == 160
            and cover["enabledTransitions"] == 656 and cover["implementationSides"] == [], "wrong abstract denominator")
    graph = permission_graph(pinned(model["states"]).decode(), cover)
    cases = json.loads(gzip.decompress(output("callback-prefixes.json.gz")))
    counts = coverage(cases, graph)
    require(counts == evidence["coverage"], "prefix counts or endpoint orders differ")
    faults = corruptions(cases, graph)
    faults.update({"wrong-bridge-target": f"unbound typed target at {q['callback']}(L{q['argument']};)V PC 5",
                   "inverted-null-branch": "unsupported releaseToPool instruction at PC 17"})
    require(set(faults) == set(q["controls"]["mutations"]) and faults == evidence["refused"],
            "an identity, missing edge, entry-count or bytecode mutation was accepted")
    first = json.loads(pinned(q["publicEntry"]))["firstOperation"]
    require("Thread.<init>()" in first, "original public-entry stop differs")
    public_entry = {"status": "open", "firstOperation": first,
                    "receipt": os.path.relpath(root / q["publicEntry"]["path"], root / case)}
    outside = {"typed": "PoolFixture$Pool.releasePooled(BufferRecycler) PC 0, before the body",
               "empty": "original releaseToPool() returned normally at PC 27"}
    require(evidence["firstOutside"] == outside, "different compiled endpoint")
    result = {"profile": PROFILE, "status": "established", "scope": q["scope"], "job": job, "sourceCommit": source,
              "collectorSha256": attempt["receiptSha256"], "receipt": str(receipt_path),
              "receiptSha256": digest(output(receipt_path.name)), "coverage": counts, "byClaim": {},
              "bindings": str(receipt_path.parent / "callback-classes.zip"),
              "returnTypeEvidence": str(receipt_path.parent / "callback-loader.txt"),
              "prefixGraph": str(receipt_path.parent / "callback-prefixes.json.gz"), "mutationsRejected": len(faults),
              "publicEntry": public_entry, "firstOutside": outside, "implementationSides": ["fix"],
              "javaScheduleDenominator": None, "wholeCaller": "open",
              "remainingPremises": ["Reach both prepared frames after safe publication.",
                                    "Linkage, casts and call-frame allocation succeed. Only the two exchanges write.",
                                    "Effects after typed entry, reentry, other writers, weaker memory orders and arbitrary histories remain open."]}
    by_question = {a["id"]: a for a in review["qualifiedQuestions"]}
    for kind, ident in q["claims"].items():
        claim = claims[ident]
        require(claim["id"] == ident and claim["role"] == "Formal obligation" and claim["subjectId"] == q["subject"]
                and claim["implementationSides"] == ["fix"] and claim["control"] == q["control"][ident]
                and set(claim["requiresRoles"]) == {"compile", "observation", "checker"}
                and claim["sides"]["fix"]["receipt"] == str(receipt_path), "unregistered conditional side or control")
        unchanged_controls({**q, "control": claim["control"]}, claim, review, job)
        names = INITIAL_SLOTS[kind]
        detail = {k: sum(counts["cases"][n][k] for n in names) for k in ("completePaths", "prefixes", "labelledPrefixEdges")}
        summary = {"initialSlots": names, **detail, "maxEntriesAtAnyPrefix": int(kind == "occupied"),
                   "entriesAtEndpoint": int(kind == "occupied"), "control": claim["control"], "receipt": str(receipt_path)}
        result["byClaim"][ident] = summary
        fixed = claim["sides"]["fix"]
        fixed.update(kind="conditional compiled-step proof", conclusion="established", conditionalCoverage=summary,
                     publicEntry=public_entry)
        fixed.pop("blocker", None)
        parent = claim["sides"]["parent"]
        parent["conclusion"] = "outside the registered repaired interval"
        qualified = by_question[ident]
        qualified.update(verdict="established", expectedRelation="conditional preservation on fix",
                         evidenceClass="conditional compiled-step proof", firstOperation=None, publicEntry=public_entry,
                         conditionalScope=q["scope"] + ", " + kind + " slot", entryConditions=evidence["entry"],
                         conditionalCoverage=summary)
        qualified["sides"]["fix"].update(outcome="established", receipt=str(receipt_path))
        qualified["sides"]["parent"]["outcome"] = parent["conclusion"]
    review["conditionalFrameTransfer"] = result
    review["evidenceClasses"] = dict(Counter(r["evidenceClass"] for r in review["qualifiedQuestions"]))
    review["metrics"]["sideConclusions"] = dict(Counter(s["kind"] for c in review["claims"] for s in c["sides"].values()))
    review["summary"] = (f"With two prepared releases on the repaired recycler, one installed recording pool received "
                         f"exactly one typed entry on every completed path. An empty recycler returned silently on both "
                         f"actors. The check covered {counts['completePaths']:,} complete instruction orders and "
                         f"{counts['prefixes']:,} prefixes. The paired JVM controls and the earlier public histories "
                         f"have separate results below.")


def render(result):
    counts = result["coverage"]
    lines = ["## Two repaired releases through typed callback entry", "",
             "With A or B installed, the first exchanging actor reached that exact pool with the original recycler. "
             "Every prefix had at most one entry for the installation. Its peer could return before or after the "
             "winner entered the typed callback. With an empty cell both actors returned silently. "
             f"[Collected proof]({result['receipt']})", "",
             "| Initial cell | Complete orders | Prefixes | Actor-labelled prefix edges | Typed entries per completed path |",
             "|---|---:|---:|---:|---:|"]
    for name in ("A", "B", "empty"):
        c = counts["cases"][name]
        lines.append(f"| {name} | {c['completePaths']:,} | {c['prefixes']:,} | {c['labelledPrefixEdges']:,} | "
                     f"{int(name != 'empty')} |")
    return [*lines, "",
            f"Every step executes one original instruction. The checker kept the peer enabled after typed entry, "
            f"rejected {result['mutationsRejected']} deliberate alterations, and matched {counts['projectedEdges']} "
            f"distinct labelled transitions and {counts['projectedStates']} states in the 656-edge, 160-state "
            f"permission model. Empty exchanges retain their actor label. "
            f"[Concrete frame graph]({result['prefixGraph']})", "",
            "The two clearing exchanges require sequential consistency and the same safely published, initialized "
            "receiver. The actual defining loader accepted both recording pools and the original recycler. "
            f"[JVM observations]({result['returnTypeEvidence']}) · [Four bound classes]({result['bindings']})", "",
            "The occupied path stops before the first instruction of the typed callback. A cast, linkage or allocation "
            "failure could leave a cleared slot without a typed entry. The empty path reaches the original return "
            "at PC 27. Deriving the entry frames from public calls first stops at thread construction in "
            f"`PoolPrefix$Other.<init>`. [Original strict stop]({result['publicEntry']['receipt']})", ""]


from qualifier_registry import Qualifier

QUALIFIER = Qualifier(PROFILE, attach, render, coverage_for_question)
