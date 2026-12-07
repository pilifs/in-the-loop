"""Commission the public exchange prefix and replay its class and independent JVM observations."""
import argparse
import gzip
import json
from collections import Counter
from itertools import combinations
from math import comb
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "examples/tools"), str(ROOT / "jobs")]
import immutable
from targets import exchange_entry, frame_transfer as frame


def refused(operation):
    try:
        operation()
    except ValueError as exc:
        return str(exc)
    raise ValueError("the registered falsifier was accepted")


def exhaustive_orders(steps):
    """Visit every instruction word independently of the graph and count its distinct prefixes."""
    words, endpoints = set(), Counter()
    for left in combinations(range(steps * 2), steps):
        order = "".join("L" if i in left else "R" for i in range(steps * 2))
        words.update(order[:i] for i in range(len(order) + 1))
        endpoints["LR" if order[-1] == "R" else "RL"] += 1
    return {"prefixes": len(words), "labelledPrefixEdges": len(words) - 1,
            "completePaths": endpoints.total(), "terminalOrders": dict(endpoints)}


def check(data, stdout, spec):
    if stdout.decode().splitlines() != ["class=" + immutable.digest(data), *spec["independentJvm"]]:
        raise ValueError("the loaded class, neighboring cell or independent JVM returns differ")
    options = {k: spec[k] for k in ("owner", "method", "descriptor", "handle", "array", "index", "returned")}
    entry = exchange_entry.bind(data, **options)
    owner, handle, cells = (frame.Ref(n) for n in ("receiver", "handle", "cells"))
    cell = frame.Cell(handle, cells, 1)
    fields = {(None, (spec["owner"], spec["handle"], "Ljava/lang/invoke/VarHandle;")): handle,
              (owner, (spec["owner"], spec["array"], "[Ljava/lang/Object;")): cells,
              (owner, (spec["owner"], spec["index"], "I")): cell.index}
    trace = entry.stacks(owner, fields, cell, 2)
    expected = [(), (handle,), (handle, owner), (handle, cells), (handle, cells, owner),
                (handle, cells, 1), (handle, cells, 1, None)]
    if [stack for _, stack in trace] != expected:
        raise ValueError("the receiver, selected fields or pushed operands differ at an instruction boundary")
    empty_frame = frame.Frame(0, (owner,), ())
    baseline = frame.Pair((empty_frame, empty_frame), (None, None))
    site = entry.instructions[0]
    first_stop = refused(lambda: frame.successors(baseline, (site, site), cell, "unused"))
    if first_stop != spec["expectedFirstStop"]:
        raise ValueError("the original frame executor stopped at a different instruction")
    failures = {}
    for method in spec["falsifiers"]:
        changed = {**options, "method": method}
        if method == "mutableIndex":
            changed["index"] = "mutable"
        failures[method] = refused(lambda: exchange_entry.bind(data, **changed))
        if failures[method] != spec["expectedRefusals"][method]:
            raise ValueError("the field control stopped before its registered edge: " + method)

    schedule = spec["schedule"]
    count = len(entry.instructions)
    if (count, schedule["suffixStepsPerActor"], schedule["actors"]) != (schedule["prefixStepsPerActor"], 1, ["L", "R"]):
        raise ValueError("the compiled path length or actor domain differs")
    complete = comb(2 * (count + 1), count + 1)
    prefixes = sum(comb(l + r, l) for l in range(count + 2) for r in range(count + 2))
    barrier = 2 * comb(2 * count, count)
    if complete == barrier or (complete, prefixes, prefixes - 1, complete // 2) != (
            schedule["completeOrders"], schedule["prefixes"], schedule["labelledPrefixEdges"], schedule["ordersPerFirstExchanger"]):
        raise ValueError("the independently registered schedule counts differ")
    full = exhaustive_orders(count + 1)

    results = {}
    exchange_frame = frame.Frame(entry.exchange.pc, (owner,), trace[-1][1])
    for name, mark in (("occupied", frame.Ref("marker", "installation")), ("empty", None)):
        neighbor = frame.Ref("neighbor")
        initial = frame.Pair((exchange_frame, exchange_frame), (neighbor, mark))
        states = frame.prefixes(initial, (entry.exchange, entry.exchange), cell, "unused")
        if set(states) != {(), (0,), (1,), (0, 1), (1, 0)}:
            raise ValueError("one of the two exchange orders is missing")
        graph = {}
        for path, state in states.items():
            key = "".join("LR"[a] for a in path)
            graph[key] = {"LR"[a]: key + "LR"[a] for a in range(2) if path + (a,) in states}
            if state.elements != (neighbor, None if path else mark):
                raise ValueError("an exchange touched another cell or retained the installation")
            for actor, active in enumerate(state.frames):
                next_frame = (frame.Frame(entry.exchange.following, (owner,), (mark if actor == path[0] else None,))
                              if actor in path else exchange_frame)
                if next_frame != active:
                    raise ValueError("the exchanged value or private frame differs from the first-exchanger equation")
        result = exchange_entry.count_orders(graph, "", (count, count), endpoints={"LR", "RL"})
        if (result["completePaths"] != complete or result["prefixes"] != prefixes
                or result["labelledPrefixEdges"] != prefixes - 1
                or result["terminalOrders"] != {"LR": complete // 2, "RL": complete // 2}
                or any(result[k] != v for k, v in full.items())):
            raise ValueError("the lifted graph omitted a prefix or changed which actor exchanged first")
        node = (0, 0, "")
        for _ in range(count + 1):
            node = dict(exchange_entry.labelled_steps(node, (count, count), graph[node[2]]))["L"]
        if node != (count, 0, "L"):
            raise ValueError("the first exchange cannot run while the peer is still at method entry")
        results[name] = result
    stacks = [[pc, [v.identity if isinstance(v, frame.Ref) else v for v in stack]] for pc, stack in trace]
    return {"firstStop": first_stop, "operandStacks": stacks, "cases": results, "rejectedFields": failures,
            "exhaustiveInstructionWords": full, "ordersIfBothStacksWereRequiredFirst": barrier,
            "ordersLostAtThatBarrier": complete - barrier,
            "firstExchangeWithPeerAtEntry": {"actor": "L", "originalPCs": [pc for pc, _ in trace],
                                             "peerPC": trace[0][0], "peerStack": []}}


def run(destination, replay):
    registration = HERE / "exchange-entry.json"
    spec = json.loads(registration.read_bytes())
    for record in spec["inputs"]:
        if immutable.digest((ROOT / record["path"]).read_bytes()) != record["sha256"]:
            raise ValueError("different registered input: " + record["path"])
    roles = json.loads((ROOT / spec["toolchains"]).read_bytes())
    jdks = {k: roles[k] for k in ("compileJdk", "jdk")}
    class_file = destination / "ExchangeEntry.class.gz"
    observations = destination / "jvm.txt"
    result = destination / "result.json"
    if replay:
        data, stdout = gzip.decompress(class_file.read_bytes()), observations.read_bytes()
    else:
        from targets import memory_order, runtime_jdk
        compiler, jvm = Path(runtime_jdk.build_home()), Path(runtime_jdk.home(21))
        if jdks != {"compileJdk": memory_order.jdk_identity(compiler), "jdk": memory_order.jdk_identity(jvm)}:
            raise ValueError("the compiler or observer differs from its pinned role")
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([compiler / "bin/javac", "--release", "21", "-g:none", "-d", tmp, HERE / "ExchangeEntry.java"],
                           check=True)
            data = (Path(tmp) / "ExchangeEntry.class").read_bytes()
            stdout = subprocess.check_output([jvm / "bin/java", "-cp", tmp, spec["owner"]])
    evidence = {**check(data, stdout, spec), "registrationSha256": immutable.digest(registration.read_bytes()),
                "classSha256": immutable.digest(data), "jvmSha256": immutable.digest(stdout), "jdkRoles": jdks}
    raw = immutable.encoded(evidence)
    if replay:
        if result.read_bytes() != raw:
            raise ValueError("replayed receiver fields or path counts differ from the collected result")
    else:
        immutable.publish(class_file, gzip.compress(data, mtime=0))
        immutable.publish(observations, stdout)
        immutable.publish(result, raw)
    return evidence


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(args.destination, args.replay), indent=2))
