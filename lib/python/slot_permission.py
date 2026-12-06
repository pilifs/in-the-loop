"""Independently check every labelled edge and prefix of the two-actor, one-slot permission model."""
from collections import defaultdict, deque
from typing import NamedTuple

import proof_coverage


PROFILE = "one-slot-permission/v1"
ACTIONS = ("link A", "link B", "select link A", "select link B", "exchange", "enter callback", "return", "throw")


class State(NamedTuple):
    slot: int = 0
    left: int = 0
    right: int = 0
    inLeft: bool = False
    inRight: bool = False
    chosen: bool = False
    entries: int = 0

    def number(self):
        """Injective over the checked scalar domains. TLC records it as the source of each edge."""
        code = self.slot + 2
        for radix, value in ((5, self.left + 2), (5, self.right + 2), (2, self.inLeft),
                             (2, self.inRight), (2, self.chosen), (3, self.entries)):
            code = code * radix + value
        return code

    def conserved(self):
        pending = (self.slot < 0, self.left < 0 and not self.inLeft, self.right < 0 and not self.inRight)
        return self.entries <= 1 and sum(pending) + self.entries == int(self.chosen)


def successors(state):
    """Specify the admitted abstract steps independently of the TLA producer."""
    result = {}
    for actor, (local, inside) in enumerate((("left", "inLeft"), ("right", "inRight"))):
        token = getattr(state, local)
        base = actor * len(ACTIONS)
        if token == 0:
            for pool in (1, 2):
                result[base + pool - 1] = state._replace(slot=state.slot or pool)
                if state.slot == 0 and not state.chosen:
                    result[base + pool + 1] = state._replace(slot=-pool, chosen=True)
            result[base + 4] = state._replace(slot=0, **{local: state.slot})
        elif getattr(state, inside):
            returned = state._replace(**{local: 0, inside: False})
            result[base + 6] = returned
            result[base + 7] = returned
        else:
            result[base + 5] = state._replace(entries=state.entries + int(token < 0), **{inside: True})
    return result


def check(rows):
    """Read the complete TLC dump as transitions, including self-loops and two different exits to one state."""
    states, edges = {}, defaultdict(dict)
    initial = None
    for row in rows:
        if set(row) != set(State._fields) | {"previous", "action"}:
            raise ValueError("the permission dump has different state fields")
        state = State(*(row[k] for k in State._fields))
        previous, action = row["previous"], row["action"]
        if (any(type(v) is not int or not -2 <= v <= 2 for v in state[:3])
                or any(type(v) is not bool for v in state[3:6])
                or type(state.entries) is not int or not 0 <= state.entries <= 2
                or (state.inLeft and not state.left) or (state.inRight and not state.right)
                or type(previous) is not int or type(action) is not int):
            raise ValueError("a permission state is outside its registered domains")
        states[state.number()] = state
        if previous == -1:
            if initial is not None or action != -1 or state != State():
                raise ValueError("the initial permission state differs")
            initial = state
        else:
            if previous < 0 or not 0 <= action < 2 * len(ACTIONS) or action in edges[previous]:
                raise ValueError("invalid or repeated labelled permission edge")
            edges[previous][action] = state
    if initial is None:
        raise ValueError("missing initial permission state")
    seen, todo = {initial}, deque([initial])
    counts = dict.fromkeys(ACTIONS, 0)
    while todo:
        state = todo.popleft()
        if not state.conserved():
            raise ValueError(f"the distinguished permission invariant fails at {state}")
        expected = successors(state)
        actual = edges.get(state.number(), {})
        try:
            proof_coverage.index_cover(expected, actual, lambda label: label)
        except ValueError as exc:
            missing = next((a for a in expected if a not in actual), None)
            where = f"actor {missing // 8} {ACTIONS[missing % 8]}" if missing is not None else "unexpected action"
            raise ValueError(f"state {state.number()}, {where}: {exc}") from exc
        for action, successor in expected.items():
            if actual[action] != successor:
                raise ValueError(f"wrong successor at state {state.number()}, actor {action // 8} {ACTIONS[action % 8]}")
            counts[ACTIONS[action % 8]] += 1
            if successor not in seen:
                seen.add(successor)
                todo.append(successor)
    if len(seen) != len(states) or set(edges) != set(states):
        raise ValueError("the permission dump contains an unreachable state or source")
    return {"profile": PROFILE, "semanticStates": len(seen), "enabledTransitions": sum(counts.values()),
            "transitionsByAction": counts, "actors": 2, "slots": 1, "poolIdentities": 2,
            "operationCountBound": None, "scope": "abstract protocol", "implementationSides": []}
