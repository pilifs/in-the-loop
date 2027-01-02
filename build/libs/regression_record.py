"""The public record that a review can cite and the test tools can look up."""
import re

FOLDER = "llm-dlc/regressions"
ID = re.compile(r"esc-[0-9a-f]{32}")
GROUPS = ("invariant", "cause", "component", "miss")
STAGES = ("review", "final pass", "integration", "automated checks", "use", "unknown")
CLASSES = ("escape", "pre-existing", "unknown", "suspected flake", "new requirement", "disputed")
REVISIONS = ("submitted", "firstFailure", "integrated", "fix")


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def known(value):
    return _text(value) and value.strip().casefold() not in ("unknown", "unassigned", "pending")


def follow_up(row, linked, demonstrated, commits, evidence, without_fix=()):
    """Read-only reconciliation. A first report never depends on any of these observations."""
    revisions = {k: row[k] if _text(row.get(k)) and row[k] in commits else "unknown" for k in REVISIONS}
    if known(row.get("fix")):
        for key in ("firstFailure", "integrated"):
            if revisions[key] == revisions["fix"] or revisions[key] not in without_fix:
                revisions[key] = "unknown"
    landed = row.get("landedAtDetection")
    if (landed not in ("yes", "no") or revisions["firstFailure"] == "unknown"
            or not _text(row.get("landingEvidence")) or row["landingEvidence"] not in evidence
            or (landed == "yes" and revisions["integrated"] == "unknown")):
        landed = "unknown"

    kind = row.get("classification", "unknown")
    owned = all(known(row.get(k)) for k in ("owner", "next", "gap", "settledBy"))
    guards = [g["selector"] for g in row.get("guards", [])]
    unlinked = [s for s in guards if s not in linked]
    unproved = [s for s in guards if s not in linked or s not in demonstrated]
    needs = []
    if kind in ("unknown", "suspected flake", "disputed"):
        needs.append("classification")
    if kind == "escape":
        if not guards or len(unlinked) == len(guards):
            needs.append("owned gap" if owned else "guard or owned gap")
        if revisions["fix"] == "unknown":
            needs.append("fix")
    if unlinked:
        needs.append("link")
    if unproved:
        needs.append("proof")
    if any(k in row for k in ("gap", "settledBy", "confirmedBy")):
        if not _text(row.get("confirmedBy")) or row["confirmedBy"] not in evidence:
            needs.append("confirmation")
    return dict(id=row["id"], classification=kind, stage=row["stage"], needs=needs,
                unlinked=unlinked, unproved=unproved, ownedGap=owned,
                landedAtDetection=landed, **revisions)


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
