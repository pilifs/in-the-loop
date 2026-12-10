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
    """Exact audited pair. Lean dispatch and scoped attempt recognition preserve v1 qualification."""
    return running == registered or (registered, running) == (
        "ab9ed11bfe7c2d67de6f34a49d151c1862493ed3843ca3accc8bf3f1e29dc8e8",
        "4fe2e2d749b85d5ed6cc8f4729902f97192a22334de2b7fc3a0a030052df3086",
    )
