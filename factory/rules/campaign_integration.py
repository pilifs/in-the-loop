"""CAM-05 decisions. No Git, clocks, delivery or canonical admission."""
from factory.base.refs import full_sha, key
from factory.rules.campaigns import DISPATCHER, digest, owner, require

SETTLED = ("refused", "never-sent")
FAILED = ("failed", "conflict")


def result(checks):
    require(checks and all(v in ("passed", "failed", "skipped", "unavailable") for v in checks.values()),
            "missing or invalid named check")
    for outcome in ("unavailable", "skipped", "failed"):
        if outcome in checks.values():
            return outcome
    return "passed"


def reviewer(view, wanted, actor):
    identity = owner(actor)
    require(identity == wanted and identity != view["manager"]
            and all(identity != m["owner"] for m in view["members"]), "need an independent reviewer")


def answer(previous, value):
    require(value in (*SETTLED, "unknown", "accepted"), "unknown writer disposition")
    require(previous is None or previous == "unknown" and value in ("refused", "accepted"),
            "settle an uncertain submission from the writer, never assume it was unsent")


def ticket(actor, view, frozen, disposition, trial, line):
    """A failure must belong to this frozen return and identify one responsible task."""
    require(actor == DISPATCHER, "only the dispatcher may reopen")
    require(view["state"] == "consolidating" and view["protected"] and not view["holds"]
            and not view["outstanding"], "consolidation must be protected and settled")
    require(disposition in SETTLED, "earlier submission is not settled")
    require(trial["operation"] == "line" and trial["freeze"] == frozen["id"]
            and frozen["candidate"] == trial["before"] == view["branch"]["head"]
            and frozen["base"] == view["branch"]["mainline"]
            and trial["line"] == full_sha(line) != frozen["base"], "wrong return or unchanged base")
    require(trial["result"] in FAILED and len(trial["affected"]) == 1, "need one attributable failure")
    task, = trial["affected"]
    receipt = frozen["members"].get(task)
    require(receipt and receipt["team"] in view["retained"], "no responsible pair")
    return dict(task=task, team=receipt["team"], expectedBase=frozen["base"], mainline=line,
                trial=digest(trial["id"]), disposition=disposition, failure=trial["result"])


def contribution(view, task, reports):
    """The reports describe the exact open round. Neither state word is a verdict."""
    held = task["held"]
    require(held and task["state"] == "in-review" and held["version"] == task["version"],
            "expected the current task in review")
    work = held["work"]
    require(work["generation"] == view["generation"] and work["manager"] == view["manager"]
            and view["outstanding"].get(work["item"]) == work["team"], "assignment changed")
    require(set(reports) == {"worker", "reviewer"}, "missing partner")
    worker, review = reports["worker"], reports["reviewer"]
    revision = full_sha(worker["revision"])
    require(revision != work["base"] and worker["seq"] < review["seq"], "need review after the final handoff")
    for role, expected in (("worker", "handoff"), ("reviewer", "reviewed")):
        r = reports[role]
        require(r["state"] == expected and r["revision"] == revision and r["phase"] == work["phase"]
                and r["base"] == work["base"] and r["round"] == work["round"]
                and r["team"] == work["team"] and r["generation"] == work["generation"],
                "different round, tenure, phase, base or candidate")
    return dict(work=work, reports=reports, revision=revision, criteria=key(task["criteria"]))


def combined(view, frozen, verdict):
    """Exactly one prospective CAM-06 submission. This is never proof of admission."""
    require(verdict["subject"] == frozen["id"] and verdict["positive"] is True, "no positive combined verdict")
    result_ = {k: view[k] for k in ("campaign", "version", "parent", "edition", "manager", "generation", "frozen")}
    result_.update(kind="canonical-return", membership=view["head"], expectedBase=frozen["base"],
                   revision=frozen["candidate"], included=sorted(key(r) for r in frozen["members"].values()),
                   review=verdict["id"], checks=key(frozen["checks"]), freeze=frozen["id"],
                   members=frozen["members"], required=frozen["required"], exceptions=frozen["exceptions"])
    return dict(result_, submission="commit/" + key(result_))
