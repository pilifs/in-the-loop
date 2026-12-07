"""Independently qualify a two-release interval from an atomic exchange through typed callback entry."""
from collections import Counter, defaultdict
from dataclasses import asdict
from io import BytesIO
import gzip
import json
import os
from pathlib import Path
from zipfile import ZipFile

from project_evidence import JobOutput, digest, job_setup, load, within
from project_pr import Problem, folder
from project_frame_transfer import permission_graph, require, unchanged_controls
from slot_permission import ACTIONS, State

PROFILE = "compiled-double-release-entry/v1"
ACTORS = "LR"
ROOT_NODE = ("-", 0, 0, "")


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
    path_counts = {ROOT_NODE: 1}
    visited, model_states, model_edges = set(), set(), set()
    completed = Counter()
    prefixes = edges = 0
    while path_counts:
        later = defaultdict(int)
        for node, ways in path_counts.items():
            key = identity(node)
            expected, before = observation(initial, node)
            require(key in rows and rows[key]["state"] == expected, f"wrong frame, slot or typed event at {key}")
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
