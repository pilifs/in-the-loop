"""Check a finite proof's declared domain and a deterministic, labelled successor relation."""

from collections import Counter, deque


def index_cover(expected, items, key, *, partial=False):
    """Index rows against an independently derived domain. A duplicate never fills a hole."""
    domain = tuple(expected)
    allowed = set(domain)
    if not domain or len(allowed) != len(domain):
        raise ValueError("the registered coverage domain is empty or repeated")
    indexed = {}
    repeated = []
    for row in items:
        member = key(row)
        if member not in allowed:
            raise ValueError(f"unregistered coverage member {member!r}")
        if member in indexed:
            repeated.append(member)
        indexed[member] = row
    missing = next((member for member in domain if member not in indexed), None)
    if repeated or (not partial and len(indexed) != len(domain)):
        details = []
        if repeated:
            details.append(f"duplicate coverage member {repeated[0]!r}")
        if len(indexed) != len(domain):
            details.append(f"first missing coverage member {missing!r}")
        raise ValueError(", ".join(details))
    return indexed


def verify_frontier(certificate, initial, actors, successors, terminal, *, location=None):
    """Reconstruct states from the root and require exactly the registered enabled edges.

    One column denotes one deterministic actor action. -1 means disabled. The
    consumer supplies the transition semantics, the admitted actors in order and
    the terminal classifier. Node numbers are untrusted. Distinct reachable
    states must stay distinct, including everything the consumer observes.
    """
    if not isinstance(certificate, dict) or certificate.get("actors") != list(actors) or not actors or len(set(actors)) != len(actors):
        raise ValueError("the frontier has different actors than the registration")
    rows = certificate.get("nodes")
    ends = certificate.get("terminals")
    if not isinstance(rows, list) or not rows or not isinstance(ends, dict):
        raise ValueError("missing initial frontier or terminal inventory")
    states = {0: initial}
    numbers = {initial: 0}
    todo = deque([0])
    terminals = {}
    transitions = 0
    while todo:
        node = todo.pop()
        state = states[node]
        row = rows[node]
        if not isinstance(row, list) or len(row) != len(actors):
            raise ValueError(f"incomplete actor row at state {node}")
        enabled = successors(state)
        for action in enabled:
            if action not in actors:
                raise ValueError(f"unregistered enabled actor {action!r} at state {node}")
        for actor, target in zip(actors, row):
            if type(target) is not int or not -1 <= target < len(rows):
                raise ValueError(f"invalid successor number at state {node} for {actor}")
            if actor not in enabled:
                if target != -1:
                    raise ValueError(f"disabled successor at state {node} for {actor}")
                continue
            if target == -1:
                detail = f" ({location(state, actor)})" if location else ""
                raise ValueError(f"missing enabled successor at state {node} for {actor}{detail}")
            following = enabled[actor]
            transitions += 1
            if target in states:
                if states[target] != following:
                    raise ValueError(f"distinct states merged on edge {node} / {actor}")
            elif following in numbers:
                raise ValueError(f"state renumbered on edge {node} / {actor}")
            else:
                numbers[following] = target
                states[target] = following
                todo.append(target)
        if not enabled:
            kind = terminal(state)
            if not isinstance(kind, str) or not kind or ends.get(str(node)) != kind:
                raise ValueError(f"wrong terminal class at state {node}: expected {kind!r}")
            terminals[node] = (kind, state)
        elif str(node) in ends:
            raise ValueError(f"runnable state {node} recorded as terminal")
    if len(states) != len(rows) or set(ends) != {str(node) for node in terminals}:
        raise ValueError("unreachable frontier rows or foreign terminal states")
    counts = Counter(kind for kind, _ in terminals.values())
    return {"states": len(states), "enabledTransitions": transitions, "terminalClasses": dict(counts)}, terminals
