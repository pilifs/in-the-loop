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
    questions = [q for q in (review.get("qualifiedQuestions") or [])
                 if isinstance(q, dict) and (q.get("role") or "").lower() == "intent"]
    if grade in ("covered", "established") and questions and all(q.get("verdict") == "established" for q in questions):
        if review.get("pairedProductProofs") and all(q.get("pairedFormal") is True for q in questions):
            return "Paired proof within registered bounds"
        if all(q.get("evidenceClass") == "finite original JVM" for q in questions):
            return "Prediction matched in finite JVM observations"
    if grade is None:
        # Legacy assessments recorded a pair of sides on each claim instead of qualifiedQuestions.
        intents = [c.get("sides") or {} for c in (review.get("claims") or [])
                   if isinstance(c, dict) and (c.get("role") or "").lower() == "intent" and isinstance(c.get("sides") or {}, dict)]
        kinds = {side.get("kind") for sides in intents for side in sides.values() if isinstance(side, dict)}
        if intents and all(set(sides) == {"parent", "fix"} for sides in intents):
            if kinds == {"finite original JVM"}:
                return "Finite JVM observations recorded"
            if kinds == {"open"}:
                return "Review remains open"
    return "Assessment reported"


def material(review):
    """Changes to the collector location and elapsed time alone do not change an assessment."""
    if not isinstance(review, dict) or review.get("state") != "reported":
        return None
    raw_metrics = review.get("metrics")
    metrics = {k: v for k, v in raw_metrics.items() if not k.endswith("Seconds")} if isinstance(raw_metrics, dict) else {}
    raw_attempts = review.get("attempts")
    attempts = [
        {k: v for k, v in row.items() if k not in ("state", "wallSeconds", "finishedAt")} if isinstance(row, dict) else row
        for row in (raw_attempts if isinstance(raw_attempts, list) else ())
    ]
    return {k: v for k, v in review.items() if k not in ("attempts", "metrics", "previousReport")} | {
        "metrics": metrics,
        "attempts": attempts,
    }


def subject(review, previous):
    match = PR.fullmatch(review.get("url") or "")
    label = f"{match[2]} #{match[3]}" if match else "Project review"
    if len(label) > 25:
        label = "Project review"
    if material(review) is not None and material(review) == material(previous):
        return label + " · Update existing review records"
    return label + " · " + outcome(review)
