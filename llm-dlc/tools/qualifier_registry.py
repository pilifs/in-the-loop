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
