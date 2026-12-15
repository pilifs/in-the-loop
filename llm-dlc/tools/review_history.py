"""Describe existing public review grades. Never qualify evidence or infer a result from job status."""
import re


PR = re.compile(r"https://github\.com/([A-Za-z0-9-]+)/([A-Za-z0-9_.-]+)/pull/([1-9][0-9]*)")


def outcome(review):
    state = review.get("state")
    if state != "reported":
        return state.capitalize() if state in ("awaiting setup", "waiting for jobs", "awaiting verification job",
                                               "blocked") else "Review pending"
    grade = review.get("primaryOutcome")
    if review.get("evidenceKind") == "lean-kernel/v1":
        return "Lean model qualified" if grade == "covered" else "Lean model review remains open"
    if grade == "refuted":
        return "Prediction refuted"
    if grade == "open":
        return "Review remains open"
    if grade == "partial":
        return "Partial result"
    if grade == "source scope established":
        return "Source scope established"
    questions = [q for q in review.get("qualifiedQuestions", []) if q.get("role", "").lower() == "intent"]
    if grade in ("covered", "established") and questions and all(q.get("verdict") == "established" for q in questions):
        if review.get("pairedProductProofs") and all(q.get("pairedFormal") is True for q in questions):
            return "Paired proof within registered bounds"
        if all(q.get("evidenceClass") == "finite original JVM" for q in questions):
            return "Prediction matched in finite JVM observations"
    return "Assessment reported"


def material(review):
    """Changes to the collector location and elapsed time alone do not change an assessment."""
    if not review or review.get("state") != "reported":
        return None
    return {k: v for k, v in review.items() if k not in ("attempts", "metrics", "previousReport")} | {
        "attempts": [{k: v for k, v in row.items() if k not in ("state", "wallSeconds", "finishedAt")}
                     for row in review.get("attempts", [])]
    }


def subject(review, previous):
    match = PR.fullmatch(review.get("url") or "")
    label = f"{match[2]} #{match[3]}" if match else "Project review"
    if len(label) > 25:
        label = "Project review"
    if material(review) is not None and material(review) == material(previous):
        return label + " · Update existing review records"
    return label + " · " + outcome(review)
