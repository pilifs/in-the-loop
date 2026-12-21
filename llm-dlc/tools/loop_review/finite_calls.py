"""Admit only calls on which the v1 candidate and the typed reader agree.

The signed program contains finite_calls_v1 verbatim. It must still cover
the exact bytes reconstructed here, including key order and omission probes.
"""
from . import controls_v1, encode, finite_calls_v1 as v1
from .finite_calls_v1 import omissions


def agrees(expected, actual):
    """Compare typed JSON, requiring every named effect even when its value is null."""
    return (controls_v1._agrees(expected, actual)
            and all(key in actual for key in expected if key != "contains"))


def admit(claim, control):
    """Refuse type ambiguities before accepting an old grade or invoking a candidate."""
    if claim["id"] == control["id"] and claim is not control and v1.inputs(claim) != v1.inputs(control):
        raise ValueError("different inputs for a self-controlled finite question")
    # The pinned rule itself checks stability before comparing the claim.
    expected = control["expected"]
    if (expected["parent"] == expected["fix"]
            and encode(expected["parent"]) != encode(expected["fix"])):
        raise ValueError("ambiguous control prediction types for the v1 publisher")
    for item in (claim, control):
        for side, row in item["sides"].items():
            if "observation" not in row:
                continue
            prediction, actual = item["expected"][side], row["observation"]
            if agrees(prediction, actual) != v1.agrees(prediction, actual):
                raise ValueError(f"ambiguous {side} observation for the v1 publisher")


def _checked(groups):
    # Complete the check before the first call, even for a single-pass input.
    groups = tuple(groups)
    for (claim, control), _ in groups:
        admit(claim, control)
    return groups


def inputs(groups):
    return v1.inputs(_checked(groups))


def answer(groups, qualify):
    return v1.answer(_checked(groups), qualify)
