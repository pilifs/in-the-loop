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
from project_frame_transfer import permission_graph, require, unchanged_controls
from project_pr import Problem, folder

PROFILE = "compiled-public-release-entry/v1"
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
    data = {role: pinned(root, ref) for role, ref in assets.items()}
    seal = json.loads(pinned(root, q["suffixSeal"]))
    member, = seal["members"]
    report = json.loads(data["sealed-review"])
    evidence = member["outcome"]["evidence"]
    require(evidence["review"] == assets["sealed-review"]["path"] and
            evidence["reviewSha256"] == digest(data["sealed-review"]) and
            report["planSha256"] == reg["predecessor"]["sha256"] and report["revisions"] == q["revisions"],
            "the sealed review has a different source or pair")
    attempt, = report["attempts"]
    job = JobOutput(root, attempt["job"])
    require(digest(job.raw) == attempt["receiptSha256"] and job.receipt["status"] == "passed"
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
