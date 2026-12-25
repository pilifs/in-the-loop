"""The public record that a review can cite and the test tools can look up."""
import re

FOLDER = "llm-dlc/regressions"
ID = re.compile(r"esc-[0-9a-f]{32}")
GROUPS = ("invariant", "cause", "component", "miss")
STAGES = ("review", "final pass", "integration", "automated checks", "use", "unknown")
CLASSES = ("escape", "pre-existing", "unknown", "suspected flake", "new requirement")


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _path(value):
    return (_text(value) and value == value.strip() and not value.startswith("~")
            and all(part not in ("", ".", "..") for part in value.partition("::")[0].split("/"))
            and not any(c in value for c in "\r\n\\"))


def valid(record, key):
    """Six fields suffice on first discovery. Never silently count an unclassified record."""
    if isinstance(record, dict) and "improvement" in record:
        proposal = record["improvement"]
        if not isinstance(proposal, dict) or not all(_text(proposal.get(k)) for k in ("cause", "change", "example", "limit")):
            return False
    return (isinstance(record, dict) and record.get("id") == key and ID.fullmatch(key) is not None
            and all(_text(record.get(k)) for k in ("id", "symptom", "evidence", "next"))
            and record.get("stage") in STAGES and record.get("classification", "unknown") in CLASSES
            and isinstance(record.get("paths"), list) and bool(record["paths"]) and all(map(_path, record["paths"]))
            and all(_text(record[k]) for k in (*GROUPS, "lesson", "owner", "vf", "date", "strategy") if k in record)
            and all(isinstance(record.get(k, []), list) for k in ("symbols", "guards", "sightings"))
            and all(map(_path, record.get("symbols", [])))
            and all(isinstance(g, dict) and _path(g.get("selector")) for g in record.get("guards", []))
            and all(isinstance(s, dict) and _text(s.get("evidence")) for s in record.get("sightings", [])))
