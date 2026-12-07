"""Compare the two original invocation frames with independent equations for each registered prefix."""
from dataclasses import asdict, replace
from itertools import product

from targets import frame_transfer as jvm
from slot_permission import ACTIONS, State


def in_actor_order(releaser, release, peer):
    return (release, peer) if releaser == 0 else (peer, release)


def expected(path, releaser, occupied, pool, cell, guards, sites):
    """Closed equations for a history, independent of the executor's instruction dispatch."""
    exchange, store, cas = sites
    peer = 1 - releaser
    nrelease = path.count(releaser)
    offered = peer in path
    peer_first = offered and path[0] == peer
    accepted = offered and (not occupied or not peer_first)
    original = jvm.Ref("A", "initial") if occupied else None
    fresh = jvm.Ref(pool, "peer")
    taken = fresh if peer_first and not occupied else original
    slot = None if nrelease else original
    if accepted and (not peer_first or not nrelease):
        slot = fresh
    receiver = jvm.Ref("r")
    value = jvm.Ref(pool)
    operands = (cell.handle, cell.array, cell.index, None)
    saved = taken if nrelease == 2 else "prior local 1"
    suffix = (operands, (taken,), ())[nrelease]
    release = jvm.Frame((exchange.pc, store.pc, store.following)[nrelease],
                        (receiver, saved), ("release stack prefix",) + suffix)
    result = (int(accepted),) if offered else operands + (value,)
    offer = jvm.Frame(cas.following if offered else cas.pc, (receiver, value), ("link stack prefix",) + result)
    elements = guards[:cell.index] + (slot,) + guards[cell.index + 1:]
    return jvm.Pair(in_actor_order(releaser, release, offer), elements)


def record_frame(path, pair, releaser, cell, actual):
    steps = path.count(releaser)
    frame = pair.frames[releaser]
    pending = (None, frame.stack[-1], frame.locals[1])[steps]
    element = pair.elements[cell.index]
    return {"path": list(path), "pcs": [f.pc for f in pair.frames],
            "enabled": [actor for actor in range(2) if path + (actor,) in actual],
            "pendingLocation": ("before exchange", "stack top", "local 1")[steps],
            "pending": asdict(pending) if pending is not None else None,
            "cell": asdict(element) if element is not None else None,
            "peerResult": pair.frames[1 - releaser].stack[-1] if 1 - releaser in path else None}


def permission(rows, releaser, occupied, pool, selected, graph):
    def token(ref):
        if ref is None:
            return 0
        identity = {"A": 1, "B": 2}[ref["identity"]]
        return -identity if ref["installation"] == selected else identity

    states = {}
    result = []
    for row in rows:
        path = tuple(row["path"])
        chosen = occupied and selected == "initial" or row["peerResult"] == 1 and selected == "peer"
        state = State(token(row["cell"]), *in_actor_order(releaser, token(row["pending"]), 0), False, False, chosen, 0)
        if not state.conserved():
            raise ValueError(f"permission is not conserved for {selected} at {path}")
        event, label = "entry before exchange", None
        if path:
            actor = path[-1]
            before = states[path[:-1]]
            if actor == releaser and path.count(actor) == 2:
                event = "stutter"
                after = before
            else:
                event = "exchange" if actor == releaser else (
                    "select link " if selected == "peer" and row["peerResult"] == 1 else "link ") + pool
                label = actor * len(ACTIONS) + ACTIONS.index(event)
                after = graph[before.number(), label]
            if state != after:
                raise ValueError(f"wrong {event} permission successor for {selected} at {path}")
        states[path] = state
        result.append({"path": list(path), "event": event, "label": label, "abstractState": state.number()})
    return {"selected": selected, "prefixes": result}


def refusal(candidate, oracle, reason):
    try:
        jvm.check_prefixes(candidate, oracle)
    except ValueError as exc:
        if reason not in str(exc):
            raise
        return str(exc)
    raise ValueError("a registered falsifier passed: " + reason)


def certificate(question, sites, cast, graph):
    exchange, store, cas = sites
    cell = jvm.Cell(jvm.Ref("Object[] element handle"), jvm.Ref("r._slots"), question["array"]["index"])
    guards = tuple(f"unaffected element {i}" for i in range(question["array"]["length"]))
    cases = []
    for releaser, occupied, pool in product(range(2), (False, True), ("A", "B")):
        peer = 1 - releaser
        actors = {"E": releaser, "S": releaser, "C": peer}
        paths = {tuple(actors[step] for step in order[:end])
                 for order in question["orders"] for end in range(len(order) + 1)}
        oracle = {path: expected(path, releaser, occupied, pool, cell, guards, sites) for path in paths}
        actual = jvm.prefixes(oracle[()], in_actor_order(releaser, (exchange, store), cas), cell, "peer", cast=cast)
        jvm.check_prefixes(actual, oracle)
        rows = [record_frame(path, actual[path], releaser, cell, actual) for path in sorted(paths, key=lambda p: (len(p), p))]
        missing = {path: state for path, state in actual.items() if not path or path[0] != peer}
        faults = {"missing-peer": refusal(missing, oracle, f"missing enabled actor {peer} at prefix ()")}
        if occupied and pool == "A":
            path = (releaser, peer, releaser)
            pair = actual[path]
            frame = pair.frames[releaser]
            saved = replace(frame.locals[1], installation="peer")
            substituted = replace(frame, locals=(frame.locals[0], saved))
            wrong = replace(pair, frames=in_actor_order(releaser, substituted, pair.frames[peer]))
            faults["same-pool-mark"] = refusal({**actual, path: wrong}, oracle, "locals[1].installation")
        selections = ("initial", "peer") if occupied else ("peer",)
        cases.append({"releaseActor": releaser, "occupied": occupied, "replacement": pool, "frames": rows,
                      "permissionChecks": [permission(rows, releaser, occupied, pool, mark, graph) for mark in selections],
                      "rejectedControls": faults})
    return cases
