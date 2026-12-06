"""Complete SC shared-access orders and the happens-before check for two compiled field-method calls."""
from dataclasses import dataclass
import hashlib
from itertools import combinations, product
import json
from typing import NamedTuple

import proof_coverage
from targets import runtime_jar


class Access(NamedTuple):
    pc: int
    field: str
    volatile: bool
    write: int | None
    return_if_zero: int | None = None


@dataclass(frozen=True)
class Actor:
    method: str
    accesses: tuple[Access, Access]
    code_sha256: str | None = None


def actors_from_class(data, owner, entries):
    """Bind all instructions, branch targets, field owners, descriptors and volatility on one verified receiver."""
    if (len(entries) != 2 or len(set(entries)) != 2 or runtime_jar.this_class(data) != owner
            or runtime_jar.super_class(data) != "java/lang/Object" or runtime_jar.interfaces(data)
            or not runtime_jar.class_flags(data) & 0x10):
        raise ValueError("register two distinct entries on one exact final direct Object receiver")
    fields = {}
    pool, methods, _ = runtime_jar._declarations(data, with_code=True, field_declarations=fields)
    ctor = methods.get(("<init>", "()V"))
    if (("<clinit>", "()V") in methods or not ctor or ctor[2] != 0 or len(ctor[1] or b"") != 5
            or ctor[1][:2] != bytes((0x2a, 0xb7)) or ctor[1][4] != 0xb1):
        raise ValueError("the default constructor or class initialization has unbound effects")
    tag, ref = pool[int.from_bytes(ctor[1][2:4], "big")]
    if tag != 10 or runtime_jar._member_ref(pool, ref) != ("java/lang/Object", "<init>", "()V"):
        raise ValueError("the receiver constructor invokes another method")

    def bind(entry):
        name, _, descriptor = entry.partition("(")
        desc = "(" + descriptor
        flags, code, handlers = methods.get((name, desc), (None, None, None))
        if not code or desc not in ("()I", "()V") or handlers or flags & (0x8 | 0x20 | 0x100 | 0x400):
            raise ValueError(f"{entry}: need an ordinary instance body returning int or void without handlers")
        ops = []
        pc = 0
        while pc < len(code):
            at = pc
            op = code[pc]
            pc += 1
            value = None
            if op in (0xb4, 0xb5):
                tag, ref = pool[int.from_bytes(code[pc:pc+2], "big")]
                target, field, kind = runtime_jar._member_ref(pool, ref) if tag == 9 else (None, None, None)
                declaration = fields.get((field, kind))
                if target != owner or kind != "I" or not declaration or declaration[0] & (0x08 | 0x10):
                    raise ValueError(f"{entry} PC {at}: expected an int instance field of the exact receiver")
                value = (field, bool(declaration[0] & 0x40))
                pc += 2
                action = "read" if op == 0xb4 else "write"
            elif 2 <= op <= 8 or op in (0x10, 0x11):
                action = "constant"
                size = {0x10: 1, 0x11: 2}.get(op, 0)
                value = int.from_bytes(code[pc:pc+size], "big", signed=True) if size else op - 3
                pc += size
            elif op == 0x9a:
                action = "if-nonzero"
                value = at + int.from_bytes(code[pc:pc+2], "big", signed=True)
                pc += 2
            elif op in (0x2a, 0xac, 0xb1):
                action = {0x2a: "this", 0xac: "ireturn", 0xb1: "return"}[op]
            else:
                raise ValueError(f"{entry} PC {at}: unsupported instruction 0x{op:02x}")
            if pc > len(code):
                raise ValueError(f"{entry} PC {at}: truncated instruction")
            ops.append((at, action, value))
        shape = tuple(i[1] for i in ops)
        def access(i, write=None, early=None):
            return Access(ops[i][0], *ops[i][2], write, early)
        if desc == "()V" and shape == ("this", "constant", "write", "this", "constant", "write", "return"):
            actions = access(2, ops[1][2]), access(5, ops[4][2])
        elif desc == "()I" and shape == ("this", "constant", "write", "this", "read", "ireturn"):
            actions = access(2, ops[1][2]), access(4)
        elif (desc == "()I" and shape == ("this", "read", "if-nonzero", "constant", "ireturn", "this", "read", "ireturn")
              and ops[2][2] == ops[5][0]):
            actions = access(1, early=ops[3][2]), access(6)
        else:
            raise ValueError(f"{entry}: the complete instruction sequence or conditional target is outside the field-method fragment")
        return Actor(entry, actions, hashlib.sha256(code).hexdigest())

    return tuple(bind(entry) for entry in entries)


def happens_before(trace):
    """The strict predecessors of each post-start event. Default initialization precedes both actors."""
    before = []
    races = []
    for i, event in enumerate(trace):
        predecessors = set()
        for j, prior in enumerate(trace[:i]):
            same_location = prior["field"] == event["field"]
            if prior["actor"] == event["actor"] or (same_location and prior["volatile"] and event["volatile"] and
                    prior["kind"] == "write" and event["kind"] == "read"):
                predecessors.add(j)
                predecessors.update(before[j])
        before.append(predecessors)
        for j, prior in enumerate(trace[:i]):
            if (j not in predecessors and prior["actor"] != event["actor"] and prior["field"] == event["field"]
                    and not event["volatile"] and "write" in (prior["kind"], event["kind"])):
                races.append([j, i])
    return [sorted(p) for p in before], races


def execution(actors, order, reads=None):
    memory = {}
    positions = [0, 0]
    returns = [None, None]
    trace = []
    for who in order:
        pc = positions[who]
        if pc == len(actors[who].accesses):
            continue
        access = actors[who].accesses[pc]
        is_write = access.write is not None
        source = None
        if is_write:
            value = access.write
        else:
            source, value = (reads or {}).get((who, pc), memory.get(access.field, (None, 0)))
        positions[who] += 1
        if is_write:
            memory[access.field] = ((who, access.pc), value)
        elif access.return_if_zero is not None and value == 0:
            returns[who] = access.return_if_zero
            positions[who] = len(actors[who].accesses)
        elif positions[who] == len(actors[who].accesses):
            returns[who] = value
        trace.append({"actor": who, "pc": access.pc, "field": access.field, "kind": "write" if is_write else "read",
                      "volatile": access.volatile, "value": value,
                      **({} if is_write else {"readFrom": list(source) if source is not None else "initial"})})
    enabled = [i for i in (0, 1) if positions[i] < len(actors[i].accesses)]
    return trace, enabled, returns


def shuffles():
    for left in combinations(range(4), 2):
        yield tuple(0 if i in left else 1 for i in range(4))


def permitted_reads(trace, before):
    """JLS 17.4.5 allowed-to-see test, including the implicit default write before all actor actions."""
    writes = {(e["actor"], e["pc"]): i for i, e in enumerate(trace) if e["kind"] == "write"}
    for i, event in enumerate(trace):
        if event["kind"] != "read":
            continue
        source = event["readFrom"]
        w = None if source == "initial" else writes.get(tuple(source))
        if source == "initial":
            if event["value"] != 0:
                return False
        elif w is None or trace[w]["field"] != event["field"] or trace[w]["value"] != event["value"]:
            return False
        if w is not None and i in before[w]:
            return False
        if any(j in before[i] and (w is None or w in before[j])
               for j in writes.values() if trace[j]["field"] == event["field"]):
            return False
    return True


def possible_returns(actors):
    """Overapproximate Java by enumerating synchronization orders and write-seen choices for ordinary reads.

    Each admitted store is unconditional and writes a constant. Guards can suppress only a read.
    The shuffles extend every synchronization order consistent with the two actors' program orders.
    Volatile reads take the last write in that order. Causality can further restrict the surviving candidates.
    """
    reads = {(who, i): act.field for who, actor in enumerate(actors) for i, act in enumerate(actor.accesses)
             if act.write is None and not act.volatile}
    writes = [(a.field, ((who, a.pc), a.write)) for who, actor in enumerate(actors) for a in actor.accesses if a.write is not None]
    alternatives = [[(None, 0)] + [w for f, w in writes if f == field] for field in reads.values()]
    outcomes = set()
    for selected in product(*alternatives):
        for order in shuffles():
            trace, _, returns = execution(actors, order, dict(zip(reads, selected)))
            before, _ = happens_before(trace)
            if permitted_reads(trace, before):
                outcomes.add(tuple(returns))
    return [list(pair) for pair in sorted(outcomes)]


def coverage(actors):
    """Check that all enabled prefixes occur, independently of the shuffle used to produce completed runs."""
    if len(actors) != 2 or any(len(a.accesses) != 2 for a in actors):
        raise ValueError("the field-method fragment admits two actors with at most two shared accesses each")
    histories = {}
    for order in shuffles():
        trace, enabled, returns = execution(actors, order)
        if enabled:
            raise ValueError("truncated SC history")
        order = tuple(e["actor"] for e in trace)
        before, races = happens_before(trace)
        histories[order] = {"order": list(order), "events": trace, "returns": returns, "happensBefore": before, "races": races}
    return check_histories(actors, list(histories.values()))


def check_histories(actors, histories):
    pending = [()]
    complete = []
    prefixes = 0
    while pending:
        order = pending.pop()
        prefixes += 1
        _, enabled, _ = execution(actors, order)
        if enabled:
            pending.extend((*order, actor) for actor in enabled)
        else:
            complete.append(order)
    if any(type(actor) is not int or actor not in (0, 1) for h in histories for actor in h["order"]):
        raise ValueError("an SC history contains an unregistered actor")
    indexed = proof_coverage.index_cover(complete, histories, lambda h: tuple(h["order"]))
    for order, row in indexed.items():
        events, _, returns = execution(actors, order)
        hb, races = happens_before(events)
        recorded = [row[k] for k in ("events", "returns", "happensBefore", "races")]
        if json.dumps(recorded, sort_keys=True) != json.dumps([events, returns, hb, races], sort_keys=True):
            raise ValueError(f"field effects, return or happens-before evidence differs at {order}")
    sc = [list(pair) for pair in sorted({tuple(h["returns"]) for h in histories})]
    candidates = possible_returns(actors)
    if not all(pair in candidates for pair in sc):
        raise ValueError("the Java overapproximation lost a sequentially consistent result")
    established = sc == candidates and not any(h["races"] for h in histories)
    return {"prefixes": prefixes, "stateIdentity": "ordered actor prefix, retaining all shared events and their read sources",
            "enabledTransitions": prefixes - 1, "exploredTransitions": prefixes - 1, "justifiedPrunedTransitions": 0,
            "terminalHistories": len(histories), "terminalClasses": {"normal": len(histories), "exceptional": 0, "blocked": 0},
            "returns": sc, "happensBeforeConsistentReturns": candidates,
            "java": "established" if established else "open", "histories": histories}
