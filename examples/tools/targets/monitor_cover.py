"""Reopen the actor frontier and caller observations of the bounded monitor fragment."""

from dataclasses import replace
import gzip
import hashlib
import json

import proof_coverage


ACTORS = ("caller", "worker-0", "worker-1")
ORDERS = ("ab", "ba", "overlap")


def modes(is_map):
    if is_map:
        return tuple(f"{keys}-{order}" for keys in ("same", "distinct") for order in ORDERS)
    return ORDERS


def jvm_observation(row, is_map):
    order = row["mode"]
    if type(order) is not int or order not in range(len(ORDERS)):
        raise ValueError("invalid JVM invocation order")
    mode = ORDERS[order]
    if is_map:
        if type(row["distinct"]) is not bool:
            raise ValueError("unregistered map key relation")
        mode = ("distinct-" if row["distinct"] else "same-") + mode
        values = tuple(row["success"])
        final = tuple((None, "A", "B").index(owner) for owner in row["owners"])
        if row["size"] != sum(owner != 0 for owner in final):
            raise ValueError("reported map size and stored owners disagree")
    else:
        values, final = tuple(row["tickets"]), row["final"]
    invoked, returned = row["invoked"], row["returned"]
    if (len(invoked) != 2 or len(returned) != 2 or len(values) != 2
            or len(set([*invoked, *returned])) != 4 or any(i >= r for i, r in zip(invoked, returned))):
        raise ValueError("incomplete or unordered JVM invocation and return events")
    events = sorted([(t, ("invoke", i)) for i, t in enumerate(invoked)]
                    + [(t, ("return", i)) for i, t in enumerate(returned)])
    return mode, (tuple(event for _, event in events), values, final)


def observation(row):
    value = row["field"]
    return (tuple(map(tuple, row["history"])), tuple(row["returns"]),
            tuple(value) if isinstance(value, (list, tuple)) else value)


def check_observations(doc, spec):
    """Check the registered orders and rederive every verdict, including the independent JVM replays."""
    from targets import monitor_histories, synchronized_map

    if doc.get("entry") != spec["entry"] or doc.get("revision") != spec["revision"]:
        raise ValueError("different monitor subject or revision")
    scope = doc["scope"]
    if (scope["memory"], scope["threads"], scope["callsPerThread"], scope["completedCalls"], scope["receivers"]) != (
            "sequentially consistent", 2, 1, 2, 1):
        raise ValueError("different monitor claim bounds")
    is_map = spec.get("model") == "synchronized-map"
    domain = modes(is_map)
    runs = doc["explorations"]
    proof_coverage.index_cover(domain, runs, lambda k: k)
    replays = proof_coverage.index_cover(domain, doc["jvmReplays"], lambda r: r["mode"])
    any_violation = False
    replayed_violation = False
    for mode in domain:
        run = runs[mode]
        if run["blockedTerminal"] != 0 or not run["completed"]:
            raise ValueError(f"{mode} has a blocked or unexamined terminal")
        seen = {}
        for row in run["completed"]:
            key = observation(row)
            history, values, final = key
            if len(history) != 4 or set(history) != {("invoke", 0), ("return", 0), ("invoke", 1), ("return", 1)}:
                raise ValueError(f"{mode} omits an invocation or response")
            if any(history.index(("return", i)) < history.index(("invoke", i)) for i in (0, 1)):
                raise ValueError(f"{mode} responds before invocation")
            if mode.endswith(("ab", "ba")):
                first = 0 if mode.endswith("ab") else 1
                if history.index(("return", first)) > history.index(("invoke", 1 - first)):
                    raise ValueError(f"{mode} violates registered serial precedence")
            answer = (synchronized_map.accepts_reservation(mode.startswith("distinct-"), history, values, final)
                      if is_map else monitor_histories.CounterProgram.accepts(history, values, final))
            if key in seen or row["linearizable"] is not answer:
                raise ValueError(f"{mode} repeats or misclassifies a terminal observation")
            seen[key] = row
            any_violation |= not answer
        replay = replays[mode]
        seen_mode, key = jvm_observation(replay["jvm"], is_map)
        match = seen.get(key)
        if (seen_mode != mode or match is None or replay["linearizable"] is not match["linearizable"]
                or not replay["matchingSchedule"] or replay["matchingSchedule"] != match["schedule"]):
            raise ValueError(f"{mode} has a foreign JVM replay")
        replayed_violation |= not replay["linearizable"]
    if any_violation and not replayed_violation:
        raise ValueError("the failing observation has no original JVM replay")
    return "refuted" if any_violation else "established"


def verify(program, order, run, certificate):
    """Compute all enabled actors independently of the scheduler's queue and its start/join dispatch."""
    from targets.monitor_histories import State, Worker, set_slot

    if order not in ORDERS:
        raise ValueError(f"unknown invocation order {order}")
    first = int(order == "ba")
    starts = ((0, 0), (1, 1)) if order == "overlap" else ((0, first), (2, 1 - first))
    joins = ((2, 0), (3, 1)) if order == "overlap" else ((1, first), (3, 1 - first))
    initial = State(0, (Worker(), Worker()), ((-1, 0),), getattr(program, "initial_memory", (0,)), ())

    def moves_from(state):
        moves = {}
        for stage, actor in starts:
            if stage == state.main and state.workers[actor].pc == -2:
                after = replace(state, main=stage + 1, workers=set_slot(state.workers, actor, Worker(-1)))
                moves["caller"] = (after, f"start {actor}")
        for stage, actor in joins:
            if stage == state.main and state.workers[actor].pc == -3:
                moves["caller"] = (replace(state, main=stage + 1), f"join {actor}")
        for actor, worker in enumerate(state.workers):
            if worker.pc not in (-2, -3):
                step = program.step(state, actor)
                if step is not None:
                    moves[ACTORS[actor + 1]] = step
        return moves

    def terminal(state):
        return "normal" if state.main == 4 and all(w.pc == -3 for w in state.workers) else "blocked"

    def location(state, actor):
        if actor == "caller":
            return f"start/join stage {state.main}"
        pc = state.workers[ACTORS.index(actor) - 1].pc
        if pc >= 0:
            return f"bytecode PC {pc}"
        return {-1: "invocation", -4: "synchronized method entry", -5: "response"}.get(pc, f"worker stage {pc}")

    counts, ends = proof_coverage.verify_frontier(
        certificate, initial, ACTORS, lambda s: {a: move[0] for a, move in moves_from(s).items()}, terminal,
        location=location)
    if (counts["states"] != run["visited"] or counts["enabledTransitions"] != run["transitions"]
            or counts["terminalClasses"].get("blocked", 0) != run["blockedTerminal"]):
        raise ValueError("recorded search totals differ from the reachable frontier")
    outcomes = set()
    for kind, state in ends.values():
        if kind == "normal":
            final = state.memory[0] if len(state.memory) == 1 else state.memory
            outcomes.add((state.history, tuple(w.result for w in state.workers), final))
    proof_coverage.index_cover(sorted(outcomes), run["completed"], observation)
    for row in run["completed"]:
        state = initial
        for actor, event in row["schedule"]:
            if actor == "main":
                label = "caller"
            elif type(actor) is int and actor in (0, 1):
                label = ACTORS[actor + 1]
            else:
                raise ValueError(f"unregistered witness actor {actor!r}")
            move = moves_from(state).get(label)
            if move is None or move[1] != event:
                raise ValueError(f"illegal witness step {actor} / {event}")
            state = move[0]
        final = state.memory[0] if len(state.memory) == 1 else state.memory
        if (terminal(state) != "normal"
                or observation(row) != (state.history, tuple(w.result for w in state.workers), final)):
            raise ValueError("witness ends before the registered observation or reaches another result")
    return counts


def pack(graphs):
    return gzip.compress(json.dumps(graphs, separators=(",", ":"), sort_keys=True).encode(), mtime=0)


def read_graphs(path, doc):
    data = (path.parent / "frontier.json.gz").read_bytes()
    if hashlib.sha256(data).hexdigest() != doc["frontier"]["sha256"]:
        raise ValueError("changed frontier bytes")
    graphs = json.loads(gzip.decompress(data))
    if graphs["sourceKey"] != doc["sourceKey"] or graphs["classSha256"] != doc["classSha256"]:
        raise ValueError("frontier belongs to a different registration or class")
    return graphs["modes"]


def reopen(path, spec, program, binding, rules):
    from targets import workflow

    record = json.loads(path.read_bytes())
    if record.get("schema") != "java-monitor-histories/v2" or record["frontier"]["rules"] != rules:
        raise ValueError("different frontier format or verifier")
    for key, expected in binding.items():
        actual = record[key]
        if key == "jdk":
            actual = {k: actual[k] for k in ("feature", "version", "release")}
            expected = {k: expected[k] for k in actual}
        if workflow.canonical_digest(actual) != workflow.canonical_digest(expected):
            raise ValueError(f"different {key} for frontier replay")
    if check_observations(record, spec) != record["status"]:
        raise ValueError("different original-JVM or terminal verdict")
    is_map = spec.get("model") == "synchronized-map"
    graphs = read_graphs(path, record)
    proof_coverage.index_cover(modes(is_map), graphs, lambda name: name)
    counts = {}
    for name in modes(is_map):
        if is_map:
            program.distinct = name.startswith("distinct-")
        counts[name] = verify(program, name.split("-")[-1], record["explorations"][name], graphs[name])
    if counts != record["frontier"]["checked"]:
        raise ValueError("different independently checked successor totals")
    return sum(v["enabledTransitions"] for v in counts.values())
