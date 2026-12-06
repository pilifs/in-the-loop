"""Independent frame and permission specifications for Jackson's two-instruction interval."""
from dataclasses import asdict, replace
from itertools import product

from targets import frame_transfer as jvm
from project_protocol import scalar_states
from slot_permission import ACTIONS, State


DETACHED = "detached"
FRESH = "fresh"
RECYCLER = jvm.Ref("recycler")


def actor_order(releaser, release, install):
    return (release, install) if releaser == 0 else (install, release)


def expected_frame_pair(releaser, replacement, path, cell, length):
    """Specify each prefix from its two public roles, without executing an instruction."""
    peer = 1 - releaser
    stored, linked = releaser in path, peer in path
    original = jvm.Ref("A", DETACHED)
    update = jvm.Ref(replacement)
    release_stack = ("release-stack-prefix",)
    link_stack = ("link-stack-prefix",)
    release = jvm.Frame(16 if stored else 15, (RECYCLER, original if stored else "prior-local-1"),
                        release_stack if stored else release_stack + (original,))
    link = jvm.Frame(21 if linked else 18, (RECYCLER, update),
                     link_stack + ((1,) if linked else (cell.handle, cell.array, cell.index, None, update)))
    elements = tuple((jvm.Ref(replacement, FRESH) if linked else None) if i == cell.index
                     else f"other-element-{i}" for i in range(length))
    return jvm.Pair(actor_order(releaser, release, link), elements)


def permission(pair, releaser, selected, cell):
    """Project the actual stack or saved local, and the actual cell, onto the TLC scalar vocabulary."""
    release = pair.frames[releaser]
    pending = release.stack[-1] if release.pc == 15 else release.locals[1]
    slot = pair.elements[cell.index]

    def token(ref):
        if ref is None:
            return 0
        pool = {"A": 1, "B": 2}[ref.identity]
        return -pool if ref.installation == selected else pool

    locals_ = actor_order(releaser, token(pending), 0)
    state = State(token(slot), *locals_, False, False,
                  selected == DETACHED or slot is not None, 0)
    if not state.conserved():
        raise ValueError("the selected installation was lost or copied at a frame prefix")
    return state


def model_edges(dump):
    edges = {}
    for row in scalar_states(dump):
        if row["action"] >= 0:
            key = row["previous"], row["action"]
            if key in edges:
                raise ValueError(f"duplicate labelled model edge {key}")
            edges[key] = State(*(row[k] for k in State._fields))
    return edges


def check_permission_paths(actual, releaser, replacement, selected, cell, graph):
    records = []
    root = permission(actual[()], releaser, selected, cell)
    # Establish that the assumed pending permission really is the model's post-exchange state.
    occupied = State(slot=-1 if selected == DETACHED else 1, chosen=selected == DETACHED)
    exchange = releaser * len(ACTIONS) + ACTIONS.index("exchange")
    if graph[occupied.number(), exchange] != root:
        raise ValueError("the post-exchange entry differs from its collected model predecessor")
    for path, pair in actual.items():
        state = permission(pair, releaser, selected, cell)
        event = "entry after exchange"
        label = None
        if path:
            before = permission(actual[path[:-1]], releaser, selected, cell)
            if path[-1] == releaser:
                event = "stutter"
                if state != before:
                    raise ValueError("the local store changed an abstract permission")
            else:
                event = ("select link " if selected == FRESH else "link ") + replacement
                label = (1 - releaser) * len(ACTIONS) + ACTIONS.index(event)
                if graph[before.number(), label] != state:
                    raise ValueError("the peer step differs from the recorded abstract installation")
        records.append({"path": list(path), "abstractState": state.number(), "event": event, "label": label})
    return {"selected": selected, "postExchangeEdge": [occupied.number(), exchange, root.number()], "prefixes": records}


def rejected(candidate, oracle, diagnostic):
    try:
        jvm.check_prefixes(candidate, oracle)
    except ValueError as exc:
        if diagnostic not in str(exc):
            raise ValueError(f"control rejected for an unrelated reason: {exc}") from exc
        return str(exc)
    raise ValueError("an intentionally wrong certificate passed")


def controls(actual, expected, releaser, same):
    peer = 1 - releaser
    omitted = {path: state for path, state in actual.items() if not path or path[0] != peer}
    if omitted[releaser, peer] != actual[peer, releaser]:
        raise ValueError("the surviving path did not preserve the original terminal state")
    result = {"missing-peer": rejected(omitted, expected, f"missing enabled actor {peer} at prefix ()")}
    if same:
        path = (peer, releaser)
        pair = actual[path]
        frame = pair.frames[releaser]
        old = frame.locals[1]
        replacement = replace(old, installation=FRESH)
        changed = replace(frame, locals=(frame.locals[0], replacement))
        wrong = replace(pair, frames=actor_order(releaser, changed, pair.frames[peer]))
        if (old.identity != replacement.identity or wrong.elements != pair.elements
                or wrong.frames[peer] != pair.frames[peer]):
            raise ValueError("the mark control also changed the Java projection")
        result["same-pool-mark"] = rejected({**actual, path: wrong}, expected,
                                            f"locals[1].installation: expected {DETACHED}, found {FRESH}")
    return result


def certificate(question, store, cas, graph):
    cell = jvm.Cell(jvm.Ref("Object[] element handle"), jvm.Ref("r._slots"), question["array"]["index"])
    records = []
    for role, identity in product(question["rolesToExchange"], question["poolIdentity"]):
        releaser = ("left", "right").index(role)
        peer = 1 - releaser
        replacement = {"same": "A", "distinct": "B"}[identity]
        actors = {"store": releaser, "install": peer}
        paths = [tuple(actors[step] for step in p) for p in question["prefixes"]]
        if set(paths) != {(), (0,), (1,), (0, 1), (1, 0)} or len(paths) != 5:
            raise ValueError("the independent oracle must include each order and each prefix")
        expected = {p: expected_frame_pair(releaser, replacement, p, cell, question["array"]["length"])
                    for p in paths}
        actual = jvm.prefixes(expected[()], actor_order(releaser, store, cas), cell, FRESH)
        jvm.check_prefixes(actual, expected)
        frames = []
        for path in paths:
            pair = actual[path]
            frame = pair.frames[releaser]
            pending = frame.stack[-1] if frame.pc == 15 else frame.locals[1]
            slot = pair.elements[cell.index]
            frames.append({"path": list(path), "pcs": [f.pc for f in pair.frames],
                           "enabled": [i for i in range(2) if path + (i,) in actual],
                           "pendingLocation": "stack top" if frame.pc == 15 else "local 1",
                           "pending": asdict(pending), "cell": asdict(slot) if slot else None,
                           "peerResult": pair.frames[peer].stack[-1] if peer in path else None})
        records.append({"releaser": role, "replacement": replacement, "frames": frames,
                        "permissionChecks": [check_permission_paths(actual, releaser, replacement, selection, cell, graph)
                                             for selection in question["selectedInstallation"]],
                        "rejectedControls": controls(actual, expected, releaser, identity == "same")})
    return records
