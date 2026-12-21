"""Follow one assignment across two frozen rosters and a separately issued review."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from run_review import Comparison, read, strict_json


EARLIER, FOLLOWUP = "proof-backlog-sweep-2", "proof-backlog-sweep-3"
ASSIGNMENT = {"type": "PR", "project": "gRPC Java", "id": "13083"}
PARENT = "a74c3982e3d547ce6dc481d9f9e6489c1ce61810"
FIX = "b73115867acdc501984e037440702a01498cffaa"
ASSESSMENT = "channel-termination-1"
CASE = f"verification/projects/grpc/grpc-java/13083/{PARENT}-{FIX}/assessments/{ASSESSMENT}"
IDENTITY = dict(url="https://github.com/grpc/grpc-java/pull/13083", assessment=ASSESSMENT,
                revisions=dict(parent=PARENT, fix=FIX))

# Independent pins at 3f44923fa45afd336d937d93c4edbd50bfdeabd1. The roster's private
# preparation cannot supply the later publication. Never follow paths from a roster.
PINS = {
    "Sweep 2": (f"llm-dlc/loops/{EARLIER}-roster.json",
                "57b5947e6d9a4c7863d12663a4c1bd7a38daa682178f5626ace4d5d7bc9ca4cb"),
    "Sweep 3": (f"llm-dlc/loops/{FOLLOWUP}-roster.json",
                "50a6e7a727ec4a468d00eda75f709bdd231fce5de90347164a4c4f61b703a464"),
    "Later review": (f"{CASE}/review.json",
                     "90e172aa56e920d6003f37b7ebb17c736309e5df8c0783d35fbfa65ba91c464b"),
}


def _matches(row, key):
    return all(row.get(k) == v for k, v in key.items())


def _first(doc):
    rows = doc["roster"]
    held = [r for r in rows if _matches(r, ASSIGNMENT)]
    if (doc["campaign"] == EARLIER and len(rows) == doc["totals"]["assignments"] and len(held) == 1
            and held[0]["disposition"].startswith("held:") and not held[0].get("revisions")):
        return f"Held among {len(rows)} assignments. The roster records no revision pair."


def _second(doc):
    if len(doc["roster"]) != 1 or doc["totals"]["assignments"] != 1:
        return None
    row, = doc["roster"]
    stats = doc["totals"]["claims"]["finiteJvm"]
    measured = [c[s] for c in row["claims"] for s in ("parent", "fix")]
    if (doc["campaign"] == FOLLOWUP and doc["predecessor"] == EARLIER
            and _matches(row, ASSIGNMENT) and _matches(row, IDENTITY)
            and row["review"]["path"] == f"{CASE}/review.md"
            and row["review"]["state"].startswith("prepared, not published")
            and len({c["id"] for c in row["claims"]}) == len(row["claims"]) == stats["questions"]
            and len(measured) == stats["measuredSides"] == stats["matchedSides"]
            and all(m["prediction"] == "matched" and m["observed"] for m in measured)):
        return (f"{len(measured)} finite JVM observations matched across both revisions "
                f"with {stats['strictProofs']} strict proofs. Publication was pending.")


def _later(doc):
    if _matches(doc, IDENTITY) and doc["schema"] == "project-pr-review/v1":
        return f"{doc['state'].capitalize()} as {doc['primaryOutcome']} for {doc['assessment']}."


def _same_observations(roster, review):
    row, = roster["roster"]
    questions = {q["id"]: q for q in review["qualifiedQuestions"]}
    claims = {c["id"]: c for c in row["claims"]}
    return (row["plan"]["sha256"] == review["planSha256"]
            and len(questions) == len(review["qualifiedQuestions"]) == len(row["claims"]) == len(claims)
            and questions.keys() == claims.keys()
            and all(questions[key]["sides"][side]["observed"]["return"] == claim[side]["observed"]
                    for key, claim in claims.items() for side in ("parent", "fix")))


def compare(root: Path, left: str, right: str) -> Comparison:
    """Present the historical order even when the caller supplies the newer run first."""
    if {left, right} != {EARLIER, FOLLOWUP}:
        raise ValueError("No assignment comparison is registered for these runs.")
    details, sources, docs = [], [], {}
    for role, summarize in (("Sweep 2", _first), ("Sweep 3", _second), ("Later review", _later)):
        path, digest = PINS[role]
        item = read(root, path, role, expected=digest)
        if item:
            source, raw = item
            doc = strict_json(raw)
            if line := summarize(doc):
                docs[role] = doc
                sources.append(source)
                details.append(f"{role} · {line}")
                continue
        details.append(f"{role} · Pinned evidence unavailable.")

    # Only the assignment, never the revision pair, can be carried back to the first roster.
    if "Sweep 2" in docs and "Sweep 3" in docs:
        other = len(docs["Sweep 2"]["roster"]) - 1
        details.append(f"The follow-up revisited this assignment alone. {other} others stayed outside its scope.")
    complete = len(sources) == len(PINS)
    if "Sweep 3" in docs and "Later review" in docs:
        if _same_observations(docs["Sweep 3"], docs["Later review"]):
            details.append("The later review matches the plan, revision pair and observed values for every question.")
        else:
            complete = False
            details.append("The later review does not match the recorded plan and observations.")
    title = "gRPC Java #13083" if sources else "Assignment comparison"
    return Comparison(title, details, sources, complete)
