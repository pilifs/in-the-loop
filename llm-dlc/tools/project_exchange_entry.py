"""Qualify two original release methods from entry to their first concrete delivery or return."""
from collections import Counter
from copy import deepcopy
from io import BytesIO
import gzip
import json
from math import comb
import os
from pathlib import Path
from zipfile import ZipFile

import project_callback_entry as suffix
from project_evidence import JobOutput, digest, job_setup, load, within
from frame_evidence import PUBLIC_RELEASE_PROFILE as PROFILE, permission_graph, require, unchanged_controls
from project_pr import Problem, folder

ACTORS = "LR"
TOP = "<unassigned>"
SLOTS = {"occupied": ["A", "B"], "empty": ["empty"]}
# Independent operand equations, in original bytecode order. The enrolment checks the field owners and flags.
STACKS = [(0, []), (3, ["handle"]), (4, ["handle", "r"]), (7, ["handle", "elements"]),
          (8, ["handle", "elements", "r"]), (11, ["handle", "elements", 32]), (12, ["handle", "elements", 32, None])]


def pinned(root, ref):
    raw = within(root, ref["path"]).read_bytes()
    require(digest(raw) == ref["sha256"], "different registered input " + ref["path"])
    return raw


def predecessor(root, plan, handoff, q):
    """Authenticate the first publication and independently replay the entire compiled suffix and model."""
    import case_helpers
    reg = plan["registration"]
    assets = {a["role"]: a for a in reg["repairedView"]["assets"]}
    executors = {"public-entry-binding": "examples/tools/targets/exchange_entry.py",
                 "frozen-frame-executor": "examples/tools/targets/frame_transfer.py",
                 "frozen-callback-binding": "examples/tools/targets/callback_entry.py",
                 "suffix-equations": "llm-dlc/tools/project_callback_entry.py"}
    require(all(assets[role]["path"] == filename for role, filename in executors.items()),
            "the sealed view does not name the executors used by this check")
    data = {role: pinned(root, ref) for role, ref in assets.items()}
    seal = json.loads(pinned(root, q["suffixSeal"]))
    member, = seal["members"]
    report = json.loads(data["sealed-review"])
    evidence = member["outcome"]["evidence"]
    require(seal["sealSha256"] == Path(q["suffixSeal"]["path"]).stem
            and evidence["review"] == assets["sealed-review"]["path"] and
            evidence["reviewSha256"] == digest(data["sealed-review"]) and
            report["planSha256"] == reg["predecessor"]["sha256"] and report["revisions"] == q["revisions"],
            "the sealed review has a different source or pair")
    attempt, = report["attempts"]
    job = JobOutput(root, attempt["job"])
    require(job.receipt["job"]["spec"]["case"] == member["entry"]
            and digest(job.raw) == attempt["receiptSha256"] and job.receipt["status"] == "passed"
            and job.receipt["sourceCommit"] == attempt["sourceCommit"] and job.receipt["fulfillment"]["state"] == "fulfilled",
            "the suffix lacks its original fulfilled collector")
    for path in job.outputs:
        job.output(path)
    for role in ("original-classes", "loader-evidence", "checked-suffix", "sealed-qualification"):
        require(job.output(assets[role]["path"]) == data[role], "foreign suffix output " + role)
    for name in ("round6Observations", "round6Qualification", "round6Limits"):
        ref = reg["finiteCallerEvidence"][name]
        require(job.output(ref["path"]) == pinned(root, ref), "different finite observation or first stop")
    old = json.loads(data["sealed-domain"])
    packet = json.loads(data["sealed-qualification"])
    coords = json.loads(data["original-coordinates"])
    require(packet["questionSha256"] == digest(data["sealed-domain"]) and packet["sourceCommit"] == attempt["sourceCommit"]
            and packet["job"] == attempt["job"] and packet["planSha256"] == report["planSha256"]
            and packet["implementationSides"] == ["fix"] and coords["jdk"] == handoff["jdk"]
            and old["previous"]["bindings"]["sha256"] == digest(data["original-coordinates"])
            and packet["firstOutside"] == q["firstOutside"], "different predecessor domain, endpoint or JDK")
    with ZipFile(BytesIO(data["original-classes"])) as jar:
        require(len(jar.namelist()) == 4 and set(jar.namelist()) == set(old["domain"]["classesInFix"]),
                "different original class archive")
        classes = {n[:-6]: jar.read(n) for n in jar.namelist()}
    require(suffix.check_binding(classes, data["loader-evidence"], old, handoff, coords) == packet["binding"],
            "original suffix no longer binds to the deployed classes")
    model = old["model"]
    cover = json.loads(pinned(root, model["result"]))["exploration"]["successorCover"]
    require(cover == json.loads(pinned(root, model["cover"]))["successorCover"] and cover["implementationSides"] == [],
            "different predecessor permission model")
    graph = permission_graph(pinned(root, model["states"]).decode(), cover)
    cases = json.loads(gzip.decompress(data["checked-suffix"]))
    checked = suffix.coverage(cases, graph)
    require(checked == packet["coverage"] == report["conditionalFrameTransfer"]["coverage"], "different suffix coverage")
    pinned(root, q["suffixProducer"])
    compiled = case_helpers.load(within(root, q["suffixProducer"]["path"]))
    binding = compiled.bind(classes, old)
    for name, rows in cases.items():
        require(compiled.explore(None if name == "empty" else name, binding) == rows,
                "executing the original instructions changes the retained suffix: " + name)
    return cases, classes[old["owner"]], old, coords, checked


def coordinates(stdout, owner_digest, coords):
    """The JVM validates reference identity by ==, the declaring fields, code source, mode and adjacent readback."""
    lines = stdout.decode().splitlines()
    observed = coords["jvmCoordinates"]
    require(lines == ["owner=" + owner_digest, "loader=app jdk.internal.loader.ClassLoaders$AppClassLoader",
                      "handle=" + observed["handleClass"] + " GET_AND_SET " + observed["exchangeType"],
                      *[p + " length=73 index=32 adjacent=33 distinct-array=true stable-fields=true separate-owner=true typed=" + event
                        for p, event in (("A", "A(r,false)"), ("B", "B(r,false)"), ("empty", "[]"))]]
            and observed["length"] == "73" and observed["index"] == "32", "unbound original fields, loader, or JVM control")


def prefix_binding(owner_bytes, old, q):
    from targets import exchange_entry, frame_transfer as jvm
    require(q["fields"] == {"handle": "SLOTS", "array": "_slots", "index": "_poolSlot"} and
            (q["length"], q["index"], q["adjacent"]) == (73, 32, 33), "unknown public field domain")
    entry = exchange_entry.bind(owner_bytes, owner=old["owner"], method=old["method"], descriptor=old["descriptor"],
                                returned="L" + old["interface"] + ";", **q["fields"])
    r, other, handle, elements, other_elements = map(jvm.Ref, ("r", "s", "handle", "elements", "separate-elements"))
    cell = jvm.Cell(handle, elements, q["index"])
    h, array, index = (entry.instructions[i].member for i in (0, 2, 4))
    fields = {(None, h): handle, (r, array): elements, (r, index): cell.index,
              (other, array): other_elements, (other, index): cell.index}
    trace = entry.stacks(r, fields, cell, q["length"])
    stacks = [(pc, [v.identity if isinstance(v, jvm.Ref) else v for v in stack]) for pc, stack in trace]
    require(stacks == STACKS, "the public operands differ before the exchange")
    rejected = {}
    for name, receiver, enrolled in (("other-receiver-array", other, cell),
                                     ("adjacent-index", r, jvm.Cell(handle, elements, q["adjacent"]))):
        try:
            entry.stacks(receiver, fields, enrolled, q["length"])
        except ValueError as exc:
            rejected[name] = str(exc)
        else:
            raise Problem("accepted " + name)
    return stacks, rejected


def arithmetic(occupied):
    """Count by the first exchange and the number of peer loads already executed, then by last endpoint."""
    prefix = sum(comb(i+j, i) for i in range(7) for j in range(7))
    winner = 10 if occupied else 4
    orders = Counter()
    for k in range(7):
        ways = comb(6+k, k)
        peer = 11-k
        prefix += 2 * ways * sum(comb(i+j, i) for i in range(winner+1) for j in range(peer+1))
        for actor, other in (("L", "R"), ("R", "L")):
            orders[actor + "/" + actor + other] += ways * comb(winner+peer-1, winner)
            orders[actor + "/" + other + actor] += ways * comb(winner+peer-1, winner-1)
    return prefix, dict(sorted(orders.items()))


def node_key(prep, tail):
    return f"{prep[0]},{prep[1]}|" + suffix.identity(tail)


def expected_state(pool, prep, tail):
    state, _ = suffix.observation(pool, tail)
    for i, n in enumerate(prep):
        progress = tail[i+1]
        if n < 6:
            require(progress == 0, "an actor exchanged before it had its operands")
            pc, operands = STACKS[n]
            state["frames"][i] = [["release", pc, ["r", TOP], operands]]
        elif progress < 2:
            # Before astore the second local has no Java value, even on the null path.
            state["frames"][i][0][2][1] = TOP
    return state


def account(pool, rows):
    """Audit every row against independent instruction progress, including the not-yet-started peer."""
    initial = ((0, 0), suffix.ROOT_NODE)
    frontier = {initial: 1}
    visited, overlaps = set(), set()
    ended = Counter()
    prefixes = edges = labelled = 0
    while frontier:
        after = Counter()
        for (prep, tail), ways in frontier.items():
            key = node_key(prep, tail)
            require(key not in visited and key in rows, "missing or repeated product state " + key)
            visited.add(key)
            row = rows[key]
            require(row["state"] == expected_state(pool, prep, tail), "wrong private frame or endpoint event at " + key)
            moves = {}
            for i, actor in enumerate(ACTORS):
                if prep[i] < 6:
                    target = list(prep)
                    target[i] += 1
                    moves[actor] = (tuple(target), tail)
                else:
                    step = dict(suffix.enabled(pool, tail)).get(actor)
                    if step is not None:
                        moves[actor] = (prep, step)
                        if tail[0] == "-":
                            overlaps.add((actor, prep[1-i]))
            require(row["next"] == {a: node_key(*n) for a, n in moves.items()}, "missing or extra enabled peer step at " + key)
            for dest in moves.values():
                after[dest] += ways
            prefixes += ways
            edges += len(moves)
            labelled += ways * len(moves)
            if not moves:
                ended[tail[0] + "/" + tail[3]] += ways
        frontier = after
    expected_prefixes, expected_orders = arithmetic(bool(pool))
    require(visited == set(rows) and overlaps == {(a,k) for a in ACTORS for k in range(7)}
            and dict(ended) == expected_orders and prefixes == expected_prefixes and labelled == prefixes-1,
            "missing overlap, unreachable row or wrong schedule multiplicity")
    return {"states": len(visited), "edgesBetweenStates": edges, "prefixes": prefixes, "labelledPrefixEdges": labelled,
            "completePaths": ended.total(), "firstExchangeAndEndpointOrder": dict(sorted(ended.items()))}


def rejected_graphs(cases):
    faults = {}
    for name, cell, key, change in [
        ("missing-overlap", "A", "6,0|-/0/0/", "drop"),
        ("wrong-endpoint-actor", "B", "6,0|L/11/0/L", "actor"),
        ("wrong-endpoint-event", "A", "6,0|L/11/0/L", "event"),
        ("invented-empty-delivery", "empty", "0,6|R/0/5/R", "typed"),
    ]:
        rows = cases[cell].copy()
        row = rows[key] = deepcopy(rows[key])
        if change == "drop":
            del row["next"]["L"]
        elif change == "typed":
            row["state"]["events"][0] = ["R", "typed", "A", "i", "r"]
        elif change == "actor":
            row["state"]["events"][0][0] = "R"
        else:
            row["state"]["events"][0] = ["L", "return"]
        try:
            account(None if cell == "empty" else cell, rows)
        except Problem as exc:
            faults[name] = str(exc)
        else:
            raise Problem("accepted " + name)
    return faults


def claim_coverage(counts, kind, receipt, control):
    names = SLOTS[kind]
    return {"initialSlots": names, "control": control, "receipt": receipt,
            "maxEntriesAtAnyPrefix": int(kind == "occupied"), "entriesAtEndpoint": int(kind == "occupied"),
            **{k: sum(counts[n][k] for n in names) for k in ("completePaths", "prefixes", "labelledPrefixEdges")}}


def coverage_for_question(result, question):
    if result.get("profile") != PROFILE:
        return None
    ident = question["id"]
    for kind, slots in SLOTS.items():
        part = result.get("byClaim", {}).get(ident)
        if (isinstance(part, dict) and part.get("initialSlots") == slots and question.get("control")
                and question.get("conditionalScope") == result["scope"] + ", " + kind + " slot"
                and part == question.get("conditionalCoverage")
                and part == claim_coverage(result["coverage"]["cases"], kind, result["receipt"], question["control"])):
            return part
    return None


def attach(root, pair, review, view, q, qfile):
    case = folder(pair)
    claims = {c["id"]: c for c in review["claims"]}
    domain = q["domain"]
    require(set(q["claims"]) == set(SLOTS) and len(set(q["claims"].values())) == 2
            and q["claims"] == domain["claims"], "both registered starting cells are required")
    formal = [claims[ident] for ident in q["claims"].values()]
    transfers = [c["sides"]["fix"].get("conditionalTransfer") for c in formal]
    if not any(transfers):
        return
    require(all(transfers) and transfers[0] == transfers[1] and transfers[0]["status"] == "established",
            "the two entry claims must name the same fulfilled check")
    rel = Path(transfers[0]["receipt"])
    require(len(rel.parts) == 3 and rel.parts[0] == "runs" and rel.name == "release-from-entry.json",
            "public entry receipt outside the registered case run")
    job = rel.parts[1]
    attempt, = (a for a in review["attempts"] if a["job"] == job)
    location = next(j.get("result") for j in view["jobs"] if j["id"] == job)
    require(location and location.get("where") not in ("staged", "staged-elsewhere"), "collect the public-entry job first")
    collected = JobOutput(root, job, location)
    source = collected.receipt["sourceCommit"]
    spec = collected.receipt["job"]["spec"]
    require(source == attempt["sourceCommit"] and attempt["receiptSha256"] == digest(collected.raw)
            and attempt["status"] == collected.receipt["status"] == "passed"
            and collected.receipt["fulfillment"]["state"] == "fulfilled" and spec["case"] == pair["entry"],
            "different or incomplete public-entry execution")

    def same_source(path):
        raw = (root / path).read_bytes()
        require(job_setup.shown(source, str(path)) == raw, "the job ran different bytes for " + str(path))
        return raw

    def output(name):
        return collected.output(str(case / rel.parent / name))

    plan, handoff = [json.loads(pinned(root, q[k])) for k in ("plan", "handoff")]
    for key in ("plan", "handoff"):
        require(q[key]["path"] == str(case / (key+".json")) and same_source(case/(key+".json")) == pinned(root,q[key]),
                "different claim plan or setup handoff")
    question_digest = digest(same_source(qfile.relative_to(root)))
    reg = plan["registration"]
    require(domain == reg["publicReleaseEntry"] and q["publicEntry"] == reg["wholeCallerStop"]
            and q["roles"] == {r:e["task"] for r,e in plan["environments"].items()}
            and q["revisions"] == review["revisions"] == handoff["revisions"] == plan["revisions"]
            and q["independentControls"] == ["q3","q4"], "different registered roles, pair or controls")
    for ref in [*reg["repairedView"]["assets"], q["suffixProducer"], q["suffixSeal"],
                reg["executableControls"]["caller"], reg["executableControls"]["fixture"]]:
        require(digest(same_source(Path(ref["path"]))) == ref["sha256"], "registered source input changed")
    for filename in ("public_releases.py", "ReleaseCoordinates.java"):
        same_source(case / "public/adapter" / filename)
    packet = json.loads(output(rel.name))
    require(packet["sourceCommit"] == source and packet["job"] == job and packet["schema"] == PROFILE
            and packet["planSha256"] == review["planSha256"] == q["plan"]["sha256"]
            and packet["questionSha256"] == question_digest and packet["scope"] == transfers[0]["scope"]
            and packet["implementationSides"] == ["fix"] and packet["wholeCaller"] == "open"
            and packet["javaScheduleDenominator"] is None and packet["controls"] == q["control"]
            and all(packet[k] == q[k] for k in ("roles","claims","subject","scope","domain","revisions","firstOutside","publicEntry")),
            "packet is for another execution, property or scope")
    command = ["python3", str(case / "public/adapter/public_releases.py"), packet["workKey"], question_digest]
    require(any(s["run"].split() == command and s.get("phase") == "proof" for s in spec["steps"]),
            "the collector did not execute the registered public caller check")
    require(set(packet["outputs"]) == {"public-release-prefixes.json.gz","release-coordinates.txt"}
            and all(digest(output(n)) == h for n,h in packet["outputs"].items()), "evidence output membership or digest differs")
    _, owner, old, coords, suffix_counts = predecessor(root, plan, handoff, q)
    coordinates(output("release-coordinates.txt"), digest(owner), coords)
    stacks, faults = prefix_binding(owner, old, q)
    require(packet["operandStacks"] == [[pc,v] for pc,v in stacks] and packet["suffixCoverage"] == suffix_counts,
            "different original stack or incomplete suffix")
    cases = json.loads(gzip.decompress(output("public-release-prefixes.json.gz")))
    require(set(cases) == {"A","B","empty"}, "expected all three cells")
    counts = {n: account(None if n == "empty" else n, rows) for n,rows in cases.items()}
    faults.update(rejected_graphs(cases))
    require(counts == packet["coverage"] and faults == packet["refused"]
            and packet["overlapWitness"] == {"L":"6,0|L/1/0/", "R":"0,6|R/0/1/"}, "changed count, witness or falsifier")
    prediction = domain["predictions"]
    for name,c in counts.items():
        if name == "empty":
            require((c["completePaths"], c["prefixes"]) == (prediction["empty"]["complete"], prediction["empty"]["prefixes"])
                    and all(sum(v for k,v in c["firstExchangeAndEndpointOrder"].items() if k.endswith(a)) ==
                            prediction["empty"]["ordersPerLastReturningActor"] for a in ACTORS),
                    "different empty-domain prediction")
        else:
            w = prediction["occupied"]
            require((c["completePaths"],c["prefixes"]) == (w["completePerPool"],w["prefixesPerPool"]) and
                    all(v == w["perFirstExchanger"]["lastTypedEntry" if k[0] == k[-1] else "lastPeerReturn"]
                        for k,v in c["firstExchangeAndEndpointOrder"].items()), "different occupied-domain prediction")

    inherited = json.loads(pinned(root, reg["finiteCallerEvidence"]["round6Limits"]))
    history = json.loads(output("history-scope.json"))
    require(q["openHistories"] == inherited["predictionsOpen"] == history["open"]
            and history["firstReceipts"] == reg["finiteCallerEvidence"] and history["wholeCaller"] == q["publicEntry"],
            "the earlier full histories or their first stops changed")
    first = json.loads(pinned(root, q["publicEntry"]))["firstOperation"]
    require("Thread.<init>()" in first, "unbound full-driver limitation")
    def link(ref):
        return os.path.relpath(root / ref["path"], root / case)
    stop = {"status":"open", "firstOperation":first, "receipt":link(q["publicEntry"])}
    archive = next(a for a in reg["repairedView"]["assets"] if a["role"] == "original-classes")
    total = {k:sum(c[k] for c in counts.values()) for k in ("completePaths","prefixes","labelledPrefixEdges","states","edgesBetweenStates")}
    result = {"profile":PROFILE,"status":"established","scope":q["scope"],"job":job,"sourceCommit":source,
              "collectorSha256":digest(collected.raw),"receipt":str(rel),"receiptSha256":digest(output(rel.name)),
              "byClaim":{},"coverage":{"cases":counts,**total},"bindings":str(rel),"returnClasses":link(archive),
              "returnTypeEvidence":str(rel.parent / "release-coordinates.txt"), "prefixGraph":str(rel.parent / "public-release-prefixes.json.gz"),
              "firstOutside":q["firstOutside"],"publicEntry":stop,"wholeCaller":"open","implementationSides":["fix"],
              "javaScheduleDenominator":None,"mutationsRejected":len(faults),
              "remainingPremises":[domain["start"],"The typed callback body, other writers, reentry, weaker ordering and further invocations need separate proofs."]}
    qualified = {r["id"]:r for r in review["qualifiedQuestions"]}
    for kind,ident in q["claims"].items():
        claim = claims[ident]
        require(claim["role"] == "Formal obligation" and claim["subjectId"] == q["subject"]
                and claim["implementationSides"] == ["fix"] and claim["control"] == q["control"][ident]
                and set(claim["requiresRoles"]) == {"compile","observation","checker"}
                and claim["sides"]["fix"]["receipt"] == str(rel), "unregistered conditional side or control")
        unchanged_controls({**q,"control":claim["control"]}, claim, review, job)
        part = claim_coverage(counts, kind, str(rel), claim["control"])
        result["byClaim"][ident] = part
        fixed = claim["sides"]["fix"]
        fixed.update(kind="conditional compiled-step proof", conclusion="established", conditionalCoverage=part, publicEntry=stop)
        fixed.pop("blocker",None)
        claim["sides"]["parent"]["conclusion"] = "outside the registered repaired interval"
        question = qualified[ident]
        question.update(verdict="established", expectedRelation="conditional preservation on fix", evidenceClass="conditional compiled-step proof",
                        firstOperation=None, publicEntry=stop, conditionalScope=q["scope"]+", "+kind+" slot", entryConditions=domain["start"],
                        conditionalCoverage=part)
        question["sides"]["fix"].update(outcome="established",receipt=str(rel))
        question["sides"]["parent"]["outcome"] = claim["sides"]["parent"]["conclusion"]
    review["conditionalFrameTransfer"] = result
    review["evidenceClasses"] = dict(Counter(r["evidenceClass"] for r in qualified.values()))
    review["metrics"]["sideConclusions"] = dict(Counter(s["kind"] for c in review["claims"] for s in c["sides"].values()))
    review["summary"] = ("From two public releaseToPool() entries on the repaired recycler, the first actor to clear an installed "
                         "pool entered that exact pool’s typed callback once with the original recycler. Its peer returned silently. "
                         "With an empty cell both actors returned silently. These results cover every admitted order from method entry. "
                         "The earlier caller histories that also require both release exits or later borrower observations remain open on both revisions.")


def render(result):
    counts = result["coverage"]
    lines = ["## Two public releases on the repaired recycler", "",
             "Both actors start at instruction zero on the same initialized receiver. Each can reach its exchange while its peer "
             "has yet to load a single operand. The table counts distinct orders, including orders that reach the same private frames. "
             f"[Collected proof]({result['receipt']})", "",
             "| Initial cell | Complete orders | Prefixes | Last endpoint for a fixed first exchanger |",
             "|---|---:|---:|---|"]
    for name in ("A", "B", "empty"):
        row = counts["cases"][name]
        ends = row["firstExchangeAndEndpointOrder"]
        endpoint = (f"{ends['L/LR']:,} peer returns last, {ends['L/RL']:,} first exchanger enters last"
                    if name != "empty" else f"{ends['L/LR']:,} peer returns last, {ends['L/RL']:,} first exchanger returns last")
        lines.append(f"| {name} | {row['completePaths']:,} | {row['prefixes']:,} | {endpoint} |")
    empty = counts["cases"]["empty"]["firstExchangeAndEndpointOrder"]
    empty_last = empty["L/LR"] + empty["R/LR"]
    return [*lines, "",
            f"Across both choices of first exchanger, each actor returned last in {empty_last:,} empty orders. "
            f"The three domains together covered {counts['completePaths']:,} complete orders and {counts['prefixes']:,} prefixes. "
            f"The checker rejected {result['mutationsRejected']} alterations, including a missing overlap and substitutions "
            f"of a receiver, index, endpoint event or actor. [Graph and control digests]({result['receipt']})", "",
            "Q15 establishes at most one typed entry at every occupied prefix and exactly one on completion. Q4 independently "
            "checked the adjacent byte-buffer identity and ownership of a separate recycler. Q16 establishes zero entries at every "
            "empty prefix and two original normal returns on completion. Q3 independently checked the empty release and retained owner. "
            f"[Original public frames and enabled actors]({result['prefixGraph']})", "",
            "The original defining loader resolved the final handle and the receiver’s own 73-element array. A clear changed element "
            "32 while the receiver fields, the adjacent marker at 33 and a second receiver’s owner retained their identities. "
            f"[JVM coordinate observations]({result['returnTypeEvidence']}) · [Four original classes]({result['returnClasses']})", "",
            "The actors already exist on a safely published receiver. Only their two sequentially consistent exchanges write. "
            "The occupied winner parks at PC 0 of `PoolFixture$Pool.releasePooled(BufferRecycler)`. The empty branch executes "
            "the original return at PC 27. Linkage, casts and frame allocation must succeed. In the full driver, the first unsupported "
            "operation is `java.lang.Thread.<init>()V` at PC 1 of `PoolPrefix$Other.<init>`. "
            f"[First strict failure]({result['publicEntry']['receipt']})", ""]


from qualifier_registry import Qualifier

QUALIFIER = Qualifier(PROFILE, attach, render, coverage_for_question)
