"""Explore two repaired release frames, one original instruction per enabled actor step."""
from collections import deque
from dataclasses import dataclass, replace

from targets import callback_entry, frame_transfer as jvm, runtime_jar

ACTORS = "LR"
OWNER = jvm.Ref("r")
POOLS = frozenset(("A", "B"))
CELL = jvm.Cell(jvm.Ref("handle"), jvm.Ref("elements"), 32)
ATOMIC_STACK = (CELL.handle, CELL.array, CELL.index, None)
UNCHANGED = tuple(jvm.Ref(f"element-{i}") for i in range(73))


@dataclass(frozen=True)
class Call:
    method: str
    frame: jvm.Frame


@dataclass(frozen=True)
class World:
    elements: tuple
    actors: tuple
    events: tuple = ()


def wire(value):
    if isinstance(value, jvm.Ref):
        return value.identity + ("@" + value.installation if value.installation else "")
    return value


def state(world):
    if any(x != y for i, (x, y) in enumerate(zip(world.elements, UNCHANGED, strict=True)) if i != CELL.index):
        raise ValueError("the release changed another array element")
    return {"slot": wire(world.elements[CELL.index]),
            "frames": [[[call.method, call.frame.pc, list(map(wire, call.frame.locals)),
                         list(map(wire, call.frame.stack))] for call in actor] for actor in world.actors],
            "events": [list(e) for e in world.events]}


def bind(classes, q):
    options = {k: q[k] for k in ("owner", "interface", "implementation", "argument", "method", "descriptor", "callback")}
    bound = callback_entry.bind(classes, **options, entry=q["guardPC"], saved_local=q["savedLocal"])
    data = classes[q["owner"]]
    sites = tuple(jvm.instruction(data, q["method"], q["descriptor"], q[k]) for k in ("initialPC", "storePC"))
    if (sites[0].following != sites[1].pc or sites[1].following != bound.null_path[0]
            or list(dict.fromkeys([s.pc for s in sites] + list(bound.call_path) + [bound.null_path[-1]])) != q["snapshot"]
            or list(bound.bridge_path) != q["bridge"]):
        raise ValueError("the registered original instruction boundaries differ")
    cast = jvm.ReturnCast("L" + q["interface"] + ";", POOLS)
    target = jvm.instruction(classes[q["implementation"]], *bound.bridge[1:], bound.bridge_path[-1])
    return bound, sites, cast, target.following


def atomic_step(world, actor, sites, cast):
    # Only the atomic segment executes here. Represent a peer already past it by its exit PC.
    # Restore its original full stack of frames afterwards, including a parked typed invocation.
    exit_frame = jvm.Frame(sites[-1].following, (), ())
    def short(calls):
        if calls and calls[-1].method == "release" and calls[-1].frame.pc in (sites[0].pc, sites[1].pc):
            return calls[-1].frame
        return exit_frame
    frames = tuple(short(c) for c in world.actors)
    pair = jvm.Pair(frames, world.elements)
    after = jvm.successors(pair, (sites, sites), CELL, None, cast=cast)[actor]
    if after.frames[1 - actor] != frames[1 - actor]:
        raise ValueError("the other actor's private frame changed")
    return after.elements, (Call("release", after.frames[actor]),)


def successors(world, binding):
    bound, sites, cast, bridge_resume = binding
    load, guard, receiver, argument, invoke = bound.call_path
    null_return = bound.null_path[-1]
    bself, barg, bcast, forward = bound.bridge_path
    for actor, calls in enumerate(world.actors):
        if not calls or calls[-1].method == "typed":
            continue
        current = calls[-1]
        f = current.frame
        elements, events = world.elements, world.events
        def at(pc, stack):
            return calls[:-1] + (Call(current.method, replace(f, pc=pc, stack=stack)),)
        if current.method == "release":
            if f.pc in (sites[0].pc, sites[1].pc):
                elements, following = atomic_step(world, actor, sites, cast)
            elif f.pc == load:
                bound.endpoint(f, OWNER, POOLS)
                following = at(guard, f.stack + (f.locals[bound.saved_local],))
            elif f.pc == guard:
                following = at(null_return if f.stack[-1] is None else receiver, f.stack[:-1])
            elif f.pc == receiver:
                following = at(argument, f.stack + (f.locals[bound.saved_local],))
            elif f.pc == argument:
                following = at(invoke, f.stack + (f.locals[0],))
            elif f.pc == invoke:
                pool, recycler = f.stack
                following = at(null_return, ()) + (Call("bridge", jvm.Frame(bself, (pool, recycler), ())),)
            elif f.pc == null_return and not f.stack and f.locals[1] is None:
                following = ()
                events += ((ACTORS[actor], "return"),)
            else:
                raise ValueError(f"open release instruction at PC {f.pc}")
        elif current.method == "bridge":
            if f.pc == bself:
                following = at(barg, f.stack + (f.locals[0],))
            elif f.pc == barg:
                following = at(bcast, f.stack + (f.locals[1],))
            elif f.pc == bcast and f.stack[-1] == OWNER:
                following = at(forward, f.stack)
            elif f.pc == forward:
                pool, recycler = f.stack
                following = at(bridge_resume, ()) + (Call("typed", jvm.Frame(0, (pool, recycler), ())),)
                events += ((ACTORS[actor], "typed", pool.identity, pool.installation, recycler.identity),)
            else:
                raise ValueError(f"open bridge instruction or cast at PC {f.pc}")
        else:
            raise ValueError("unbound current method")
        yield ACTORS[actor], World(elements, jvm.put(world.actors, actor, following), events)


def key(first, counts, events):
    return f"{first}/{counts[0]}/{counts[1]}/" + "".join(e[0] for e in events)


def explore(initial, binding):
    start = jvm.Frame(binding[1][0].pc, (OWNER, None), ATOMIC_STACK)
    calls = ((Call("release", start),), (Call("release", start),))
    value = jvm.Ref(initial, "i") if initial else None
    root = World(jvm.put(UNCHANGED, CELL.index, value), calls)
    todo = deque([("-", (0, 0), root)])
    rows = {}
    while todo:
        first, counts, world = todo.popleft()
        node = key(first, counts, world.events)
        evidence = state(world)
        if node in rows:
            if rows[node]["state"] != evidence:
                raise ValueError("two prefixes lost distinct frame state")
            continue
        edges = {}
        for label, after in successors(world, binding):
            actor = ACTORS.index(label)
            next_counts = jvm.put(counts, actor, counts[actor] + 1)
            leader = label if first == "-" else first
            edges[label] = key(leader, next_counts, after.events)
            todo.append((leader, next_counts, after))
        rows[node] = {"state": evidence, "next": edges}
    return rows


def altered_binding(classes, q, fault):
    """Mutate one decoded instruction in memory and retain the first rejection. Never execute mutated classes."""
    if fault == "inverted-null-branch":
        name, method, desc, pc = q["owner"], q["method"], q["descriptor"], q["snapshot"][3]
    else:
        name, method = q["implementation"], q["callback"]
        desc, pc = "(L" + q["argument"] + ";)V", q["bridge"][-1]
    pool, _, body, _ = callback_entry.concrete_method(classes[name], method, desc)
    if classes[name].count(body) != 1:
        raise ValueError("cannot identify the unique original method body for the control")
    modified = bytearray(body)
    if fault == "inverted-null-branch":
        modified[pc] = 0xc7
    else:
        # Change only the invokevirtual target. An unrelated methodref is a valid constant-pool index.
        expected = (name, method, "(L" + q["owner"] + ";)V")
        other = next(i for i, item in pool.items() if item[0] == 10
                     and runtime_jar._member_ref(pool, item[1]) != expected)
        modified[pc+1:pc+3] = other.to_bytes(2, "big")
    replacement = {**classes, name: classes[name].replace(body, bytes(modified))}
    try:
        bind(replacement, q)
    except ValueError as exc:
        return str(exc)
    raise ValueError(f"{fault} was accepted")
