"""Check a finite concrete graph against the verified two-actor slot permission relation."""
from collections import Counter, deque
from typing import NamedTuple

from slot_permission import ACTIONS, State, successors as model_successors


class Edge(NamedTuple):
    target: object
    actions: tuple[int, ...]


def check(rows, initial, *, successors, project, model):
    """Check initialization and closure, including cycles and observable self-loops.

    The caller authenticates the complete model and original implementation, supplies a concrete
    initial state projecting to the empty model, and independently rederives each enabled move.
    A move is keyed by (actor, choice). Its ordered abstract actions include observable operations
    even when the model state is unchanged. An empty action sequence denotes a private step.
    The concrete state and projection must retain every distinction the registered property uses.
    """
    if initial not in rows or project(initial) != State():
        raise ValueError("the initial concrete state does not establish the empty permission state")
    seen = {initial}
    todo = deque([initial])
    model_states = {State()}
    model_edges = set()
    allowed = {}
    by_action = Counter()
    edges = private = terminals = 0
    while todo:
        state = todo.popleft()
        expected = successors(state)
        actual = rows[state]
        if actual.keys() != expected.keys():
            raise ValueError(f"concrete choices differ at {state!r}: missing {expected.keys() - actual.keys()}, "
                             f"extra {actual.keys() - expected.keys()}")
        if not actual:
            terminals += 1
        for key, edge in actual.items():
            actor, _ = key
            if type(actor) is not int or actor not in (0, 1) or edge != expected[key]:
                raise ValueError(f"concrete successor or action differs at {state!r} for {key!r}")
            if edge.target not in rows:
                raise ValueError(f"successor has no concrete row at {state!r} for {key!r}")
            current = project(state)
            edges += 1
            private += int(not edge.actions)
            for action in edge.actions:
                if type(action) is not int or action // len(ACTIONS) != actor:
                    raise ValueError(f"abstract action belongs to another actor at {state!r} for {key!r}")
                source = current.number()
                if current not in allowed:
                    allowed[current] = model_successors(current)
                following = model.get((source, action))
                if following is None or following != allowed[current].get(action) or not following.conserved():
                    raise ValueError(f"missing or unsafe permission step from {source} for actor action {action}")
                current = following
                model_states.add(current)
                model_edges.add((source, action, current.number()))
                by_action[ACTIONS[action % len(ACTIONS)]] += 1
            if current != project(edge.target):
                raise ValueError(f"permission projection differs after {state!r} for {key!r}")
            if edge.target not in seen:
                seen.add(edge.target)
                todo.append(edge.target)
    if len(seen) != len(rows):
        raise ValueError("concrete graph includes unreachable rows")
    return {"concreteStates": len(seen), "concreteEdges": edges, "terminalStates": terminals,
            "privateEdges": private, "visibleEdges": edges - private, "modelStepsByAction": dict(sorted(by_action.items())),
            "distinctModelStates": len(model_states), "distinctModelEdges": len(model_edges)}
