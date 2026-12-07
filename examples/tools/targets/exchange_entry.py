"""Bind the public field reads that supply a clearing exchange and compose their actor steps."""
from collections import Counter
from dataclasses import dataclass

from targets import callback_entry, change_inventory, frame_transfer, runtime_jar


@dataclass(frozen=True)
class Entry:
    instructions: tuple[frame_transfer.Instruction, ...]
    exchange: frame_transfer.Instruction

    def stacks(self, receiver, fields, cell, array_length):
        """Operand stacks at each boundary. Instance reads use the actual receiver identity as their key."""
        references = (receiver, cell.handle, cell.array)
        if (any(not isinstance(ref, frame_transfer.Ref) or not isinstance(ref.identity, str)
                or not ref.identity or ref.installation is not None
                for ref in references) or len(set(references)) != len(references)):
            raise ValueError("the receiver, handle and array need distinct non-null object identities")
        if (type(array_length) is not int or type(cell.index) is not int
                or not 0 <= cell.index < array_length <= 0x7fffffff):
            raise ValueError("the enrolled index must be inside the enrolled array")
        stack = []
        trace = []
        for site in self.instructions:
            trace.append((site.pc, tuple(stack)))
            if site.opcode == 0x2a:
                stack.append(receiver)
            elif site.opcode == 0x01:
                stack.append(None)
            elif site.opcode in (0xb2, 0xb4):
                base = None if site.opcode == 0xb2 else stack.pop()
                key = (base, site.member)
                if key not in fields:
                    raise ValueError(f"no bound value for {site.member[1]} on the selected object at PC {site.pc}")
                stack.append(fields[key])
            else:
                raise ValueError(f"unbound public prefix instruction at PC {site.pc}")
        if (len(stack) != 4 or type(stack[2]) is not int
                or tuple(stack) != (cell.handle, cell.array, cell.index, None)):
            raise ValueError("the public field reads do not supply the enrolled clearing exchange operands")
        trace.append((self.exchange.pc, tuple(stack)))
        return tuple(trace)


def bind(data, *, owner, method, descriptor, handle, array, index, returned):
    """Check every entry instruction through the reference to the signature-polymorphic exchange."""
    if (runtime_jar.this_class(data) != owner or runtime_jar.class_flags(data) & 0x0600
            or not descriptor.startswith("()")):
        raise ValueError("the entry requires the declared no-argument method on an exact concrete receiver")
    _, _, body, handlers = callback_entry.concrete_method(data, method, descriptor)
    if handlers:
        raise ValueError("exception handlers are outside the enrolled prefix")
    frame_transfer.ReturnCast(returned, frozenset())
    fields = {}
    runtime_jar._declarations(data, field_declarations=fields)
    sites = []
    required = ((0xb2, (handle, "Ljava/lang/invoke/VarHandle;")), (0x2a, None),
                (0xb4, (array, "[Ljava/lang/Object;")), (0x2a, None), (0xb4, (index, "I")), (0x01, None))
    offsets = iter(change_inventory.instructions(body))
    for opcode, field in required:
        pc, op = next(offsets, (len(body), None))
        if op != opcode:
            raise ValueError(f"unsupported exchange entry instruction at {method} PC {pc}")
        site = frame_transfer.instruction(data, method, descriptor, pc)
        if field is not None:
            flags = fields.get(field)
            # ACC_STATIC, ACC_FINAL and ACC_VOLATILE. Instance reads must resolve on this exact class.
            expected_flags = 0x18 if opcode == 0xb2 else 0x10
            if site.member != (owner, *field) or flags is None or flags & 0x58 != expected_flags:
                raise ValueError(f"unbound stable field {owner}.{field[0]} at {method} PC {pc}")
        sites.append(site)
    pc, op = next(offsets, (len(body), None))
    if op != 0xb6:
        raise ValueError(f"missing clearing exchange at {method} PC {pc}")
    exchange = frame_transfer.instruction(data, method, descriptor, pc)
    if exchange.member != (frame_transfer.VH, "getAndSet", frame_transfer.EXCHANGE_ARGS + returned):
        raise ValueError(f"different atomic operation or invocation descriptor at {method} PC {pc}")
    return Entry(tuple(sites), exchange)


def labelled_steps(node, prefix_lengths, suffix_moves):
    """At a public-entry product state, each actor can execute its next prefix or suffix instruction."""
    left, right, suffix = node
    if suffix_moves.keys() - {"L", "R"}:
        raise ValueError("unexpected actor in the qualified suffix")
    for actor, progress, limit in zip(("L", "R"), (left, right), prefix_lengths, strict=True):
        if not 0 <= progress <= limit:
            raise ValueError("actor is outside its registered prefix")
        if progress < limit:
            target = (left + 1, right, suffix) if actor == "L" else (left, right + 1, suffix)
            yield actor, target
        elif actor in suffix_moves:
            yield actor, (left, right, suffix_moves[actor])


def count_orders(successors, root, prefix_lengths, *, endpoints):
    """Prepend two independent straight-line paths to an already qualified, instruction-layered suffix.

    A prefix has no shared effect and stays enabled until its actor can enter the suffix. The caller
    establishes that premise for the registered fields and writers. Suffix node identities must
    preserve the registered observations, including actor and endpoint order. The caller identifies
    the completed endpoints. A truncated or blocked leaf cannot count as completion.
    """
    if (len(prefix_lengths) != 2 or any(type(n) is not int or n < 0 for n in prefix_lengths)
            or root not in successors or set(successors[root]) != {"L", "R"}):
        raise ValueError("the domain needs two enabled starting actors and two finite prefix lengths")
    endpoints = frozenset(endpoints)
    frontier = {(0, 0, root): 1}
    seen, reached = set(), set()
    terminals = Counter()
    edges = prefixes = labelled = 0
    while frontier:
        following = Counter()
        for node, ways in frontier.items():
            suffix = node[2]
            if node in seen or suffix not in successors:
                raise ValueError("a suffix edge leaves the graph or reaches a state at a different instruction depth")
            seen.add(node)
            reached.add(suffix)
            prefixes += ways
            enabled = 0
            for _, target in labelled_steps(node, prefix_lengths, successors[suffix]):
                following[target] += ways
                enabled += 1
            edges += enabled
            labelled += enabled * ways
            if not enabled:
                if suffix not in endpoints:
                    raise ValueError("the suffix stops outside a registered endpoint")
                terminals[suffix] += ways
        frontier = following
    if reached != successors.keys() or terminals.keys() != endpoints:
        raise ValueError("the suffix has unreachable rows or different endpoints")
    return {"states": len(seen), "edgesBetweenStates": edges, "prefixes": prefixes,
            "labelledPrefixEdges": labelled, "completePaths": terminals.total(), "terminalOrders": dict(terminals)}
