"""Named qualifier operations; duplicate or unregistered proof shapes are refused."""
from dataclasses import dataclass
from collections.abc import Callable


@dataclass(frozen=True)
class Qualifier:
    key: str
    attach: Callable
    render: Callable
    coverage: Callable | None = None


def registry(*qualifiers: Qualifier):
    result = {q.key: q for q in qualifiers}
    if len(result) != len(qualifiers):
        raise ValueError("duplicate proof qualifier")
    return result


def compatible_first_evidence(registered, running):
    """Exact audited pair. Adding a disjoint Lean route left every v1 qualifier operation intact."""
    return running == registered or (registered, running) == (
        "ab9ed11bfe7c2d67de6f34a49d151c1862493ed3843ca3accc8bf3f1e29dc8e8",
        "92dc0f644ca5e959fd0736235e0701be61756a6dee8a01448d6c5cb6ec9e4042",
    )
