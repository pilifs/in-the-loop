"""The finite part of a project verdict, shared by publication and offline branch replay."""
from typing import NamedTuple


class Decision(NamedTuple):
    verdict: str
    sides: dict
    reason: str | None


def _both(claim):
    return (set(claim["sides"]) == {"parent", "fix"} and set(claim.get("expected") or {}) == {"parent", "fix"}
            and all(row["kind"] == "finite original JVM" and row["conclusion"] == "matched" and row.get("receipt")
                    for row in claim["sides"].values()))


def _returns(claim, control, agrees):
    """Check each side's registered return prediction against its receipt and unchanged control."""
    if (claim["id"] == control["id"] or control["expected"]["parent"] != control["expected"]["fix"]
            or set(claim["sides"]) != {"parent", "fix"}):
        return {}
    verdicts = {}
    for side, row in claim["sides"].items():
        expected = claim["expected"][side]
        observed = row.get("observation")
        if (not isinstance(expected, dict) or set(expected) not in ({"return"}, {"contains"})
                or not isinstance(observed, dict) or set(observed) != {"return"}
                or row["kind"] != "finite original JVM" or not row.get("receipt")):
            return {}
        if "contains" in expected and (not isinstance(observed["return"], str)
                or not isinstance(expected["contains"], list) or not expected["contains"]
                or not all(isinstance(part, str) and part for part in expected["contains"])):
            return {}
        matched = agrees(expected, observed)
        if row["conclusion"] != ("matched" if matched else "unexpected difference"):
            return {}
        verdicts[side] = "established" if matched else "refuted"
    return verdicts


def qualify(claim, control, agrees):
    """Decide an otherwise open question from graded observations and its named control."""
    if (set(claim.get("expected") or {}) != {"parent", "fix"} or not claim.get("falsifier")
            or not claim.get("domain")):
        return Decision("open", {}, "Incomplete registration")
    if (not control or control["role"].lower() not in ("control", "preservation")
            or claim["id"] == control["id"] and claim["role"].lower() != "control"):
        return Decision("open", {}, "Missing independent control")
    if not _both(control):
        return Decision("open", {}, f"Control {control['id']} needs matching readings on both revisions")
    if _both(claim):
        return Decision("established", {}, None)
    verdicts = _returns(claim, control, agrees)
    if "refuted" in verdicts.values():
        return Decision("refuted", verdicts, "A return prediction failed with an unchanged control")
    return Decision("open", {}, "A missing or different reading cannot establish a finite counterexample here")
