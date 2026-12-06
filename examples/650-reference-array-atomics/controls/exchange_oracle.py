"""Independent prefix equations for the numbered mailbox fixture's registered exchange, store and offer."""
from dataclasses import replace
from itertools import product

from targets import change_inventory, frame_transfer as ft, runtime_jar


def sites(data, spec):
    methods = runtime_jar._declarations(data, with_code=True)[1]
    calls = []
    for role in ("release", "offer"):
        method = spec["methods"][role]
        name, desc = method["name"], method["descriptor"]
        body = methods[name, desc][1]
        call, = (ft.instruction(data, name, desc, pc) for pc, op in change_inventory.instructions(body) if op == 0xb6)
        calls.append(call)
    exchange, cas = calls
    store = ft.instruction(data, exchange.method, exchange.descriptor, exchange.following)
    if (exchange.member != (ft.VH, "getAndSet", ft.EXCHANGE_ARGS + "Ljava/lang/String;")
            or store.opcode != 0x4c or cas.member != (ft.VH, "compareAndSet", ft.OBJECT_CAS)):
        raise ValueError("different exchange cast, store or offer instruction")
    return exchange, store, cas


def actor_pair(releaser, release, peer):
    return (release, peer) if releaser == 0 else (peer, release)


def expected_prefixes(sites_, cell, releaser, initial, value):
    exchange, store, cas = sites_
    r, p = releaser, 1 - releaser
    paths = [(), (r,), (p,), (r, r), (r, p), (p, r), (r, r, p), (r, p, r), (p, r, r)]
    release_operands = (cell.handle, cell.array, cell.index, None)
    offer_operands = (cell.handle, cell.array, cell.index, None, value)
    new = ft.Ref(value.identity, "offer")
    states = {}
    for path in paths:
        exchanged, offered, stored = r in path, p in path, path.count(r) == 2
        peer_first = bool(path) and path[0] == p
        accepted = offered and (initial is None or not peer_first)
        returned = new if peer_first and initial is None else initial
        element = None if exchanged else initial
        if accepted and (not exchanged or not peer_first):
            element = new
        release_pc = store.following if stored else store.pc if exchanged else exchange.pc
        stack = release_operands if not exchanged else () if stored else (returned,)
        release = ft.Frame(release_pc, (cell.array, returned if stored else None), stack)
        peer = ft.Frame(cas.following if offered else cas.pc, (cell.array, value),
                        (int(accepted),) if offered else offer_operands)
        states[path] = ft.Pair(actor_pair(r, release, peer), (ft.Ref("guard"), element, ft.Ref("guard")))
    return states


def check(data, spec):
    exchange, store, cas = bound = sites(data, spec)
    cell = ft.Cell(ft.Ref("handle"), ft.Ref("mailbox"), 1)
    cast = ft.ReturnCast("Ljava/lang/String;", frozenset({"A", "B"}))
    cases = []
    serial = {}
    domain = spec["entry"]
    if (domain["releaser"] != [0, 1] or domain["occupied"] != [False, True]
            or domain["replacement"] != ["A", "B"]):
        raise ValueError("the fixture needs both actors, both initial states and both replacement identities")
    for r, occupied, name in product(domain["releaser"], domain["occupied"], domain["replacement"]):
        initial = ft.Ref("A", "initial") if occupied else None
        value = ft.Ref(name)
        expected = expected_prefixes(bound, cell, r, initial, value)
        p = 1 - r
        programs = actor_pair(r, (exchange, store), cas)
        actual = ft.prefixes(expected[()], programs, cell, "offer", cast=cast)
        ft.check_prefixes(actual, expected)
        for peer_first, path in [(False, (r, r, p)), (True, (p, r, r))]:
            state = actual[path]
            saved = state.frames[r].locals[1]
            current = state.elements[1]
            observed = " ".join((
                str(occupied).lower(), name, str(peer_first).lower(), saved.identity if saved else "-",
                str(bool(state.frames[p].stack[-1])).lower(), current.identity if current else "-",
                str(state.elements[0] == state.elements[2] == ft.Ref("guard")).lower()))
            if serial.setdefault((occupied, name, peer_first), observed) != observed:
                raise ValueError("exchanging actor roles changed a serial projection")
        missing = {path: state for path, state in actual.items() if not path or path[0] != p}
        faults = {"omittedPeer": refusal(missing, expected, f"missing enabled actor {p} at prefix ()")}
        if occupied and name == "A":
            path = (r, p, r)
            endpoint = actual[path]
            frame = replace(endpoint.frames[r], locals=(cell.array, ft.Ref("A", "offer")))
            altered = replace(endpoint, frames=actor_pair(r, frame, endpoint.frames[p]))
            faults["swappedInstallation"] = refusal({**actual, path: altered}, expected, "locals[1].installation")
        cases.append({"releaseActor": r, "occupied": occupied, "replacement": name, "prefixes": len(actual),
                      "edges": len(actual) - 1, "completeOrders": sum(len(path) == 3 for path in actual),
                      "rejectedControls": faults})
    rows = [serial[k] for k in sorted(serial)]
    if rows != spec["serialRows"]:
        raise ValueError("the compiled serial projections differ from the registered JVM table")
    return {"cases": cases, "serialRows": rows, "sites": [site.__dict__ for site in bound]}


def refusal(changed, expected, diagnostic):
    try:
        ft.check_prefixes(changed, expected)
    except ValueError as exc:
        if diagnostic not in str(exc):
            raise
        return str(exc)
    raise ValueError("the corrupted prefix relation passed")
