"""Campaign branch v1. One private head, moved from an expected decision by the manager. Observations come in as plain values."""
from __future__ import annotations

from factory.base import pairing
from factory.base.refs import full_sha, identifier
from factory.rules.campaigns import DISPATCHER, TERMINAL, digest, owner, require

# What each decision names besides the head it leaves behind.
ACTIONS = {"open": {"workspace", "folder"}, "advance": {"revision"}, "incorporate": {"mainline"}, "keep": {"revision"}, "retire": set()}
SCOPE = ("version", "campaign", "parent", "edition", "frozen", "manager", "generation")
WORK = {*SCOPE, "membership", "task", "attempt", "team", "round", "phase", "base", "kind", "revision", "review", "checks"}
MAINLINE = {*SCOPE, "membership", "kind", "expectedHead", "mainline", "revision", "review", "checks"}


# What Git has to show first, observed by the caller.
WHY = {
    "committed": "supply an exact committed, conflict-free revision",
    "descends": "the revision doesn't descend from the expected head",
    "included": "the revision doesn't contain what the receipt accepted",
    "based": "the contribution doesn't descend from the base in its receipt",
    "fresh": "the branch already contains this",
    "separate": "the revision brings in more of the mainline than the branch records",
    "alone": "the revision brings in commits that the receipt doesn't name",
    "idle": "preserve the edits or private commits in the integration workspace first",
}
MERGED = ("committed", "descends", "included", "fresh", "separate", "alone")
NEEDS = {"open": (), "advance": (*MERGED, "based"), "incorporate": MERGED, "keep": ("committed", "fresh"), "retire": ("idle",)}


def step(state, data):
    """The branch after one recorded decision. The journal's order is the only one there is."""
    action, head = data["action"], full_sha(data["head"])
    require(action in ACTIONS and ACTIONS[action] == {k for k in ("workspace", "folder", "revision", "mainline") if k in data},
            "wrong fields for branch decision")
    if action == "open":
        require(state is None, "the campaign already has a branch")
        return dict(head=head, mainline=head, heads=[head], kept=[], workspace=data["workspace"], folder=digest(data["folder"]), retired=False)
    require(state, "the campaign has no branch yet")
    require(not state["retired"], "the branch is retired")
    if action in ("advance", "incorporate"):
        require(head not in state["heads"], "the branch already had this head")
        state = dict(state, head=head, heads=[*state["heads"], head])
        return dict(state, mainline=full_sha(data["mainline"])) if action == "incorporate" else state
    require(head == state["head"], "this decision doesn't move the head")
    if action == "retire":
        return dict(state, retired=True)
    require(full_sha(data["revision"]) not in state["kept"], "already kept")
    return dict(state, kept=[*state["kept"], data["revision"]])


def kind(receipt):
    """What a receipt of CAM-05 moves the branch by. A superseded record or the canonical return moves nothing."""
    named = receipt.get("kind") if isinstance(receipt, dict) else None
    require(named in ("local-acceptance", "mainline-acceptance"), "this receipt accepts nothing into the branch")
    require(set(receipt) == (WORK if named == "local-acceptance" else MAINLINE), "incomplete or unknown receipt")
    return "advance" if named == "local-acceptance" else "incorporate"


def bound(receipt, view, branch, bases):
    """Whether the receipt speaks of this campaign, its manager and a base that its round really had. No verdict is judged here.
    BASES has the heads that each round's worker started from or moved to, by team and round."""
    action = kind(receipt)
    require(all(type(receipt[k]) is type(view[k]) and receipt[k] == view[k] for k in SCOPE),
            "the receipt is of another campaign, edition or manager")
    require(receipt["membership"] in [entry["id"] for entry in view["history"]], "the receipt names an unknown membership")
    for field in ("review", "checks"):
        digest(receipt[field])
    full_sha(receipt["revision"])
    if action == "incorporate":
        require(receipt["expectedHead"] == branch["head"], "the receipt expects another head")
        full_sha(receipt["mainline"])
        return
    require(type(receipt["attempt"]) is int and receipt["attempt"] > 0, "expected a numbered attempt")
    identifier(receipt["task"])
    for field in ("phase", "round"):
        require(isinstance(receipt[field], str), f"expected a {field}")
        pairing.word(receipt[field], field)
    had = bases.get((receipt["team"], receipt["round"]))
    require(receipt["team"] in view["retained"] and had, "no such round of a retained team")
    require(receipt["base"] in had and receipt["base"] in branch["heads"], "the contribution starts from no head that its round had")


def allowed(branch, view, actor, data, seen):
    """Decide one step on what was observed. SEEN holds the caller's Git observations, each true, false or missing."""
    action = data["action"]
    dispatcher = actor == DISPATCHER
    require(dispatcher or owner(actor) == view["manager"], "not the current manager")
    require(data["generation"] == view["generation"] and data["membership"] == view["head"], "stale membership or manager generation")
    after = step(branch, data)
    if action == "retire":
        require(dispatcher, "only the fixture dispatcher can do this")
        require(not view["retained"], "release every team first")
    elif action == "open":
        require(view["state"] not in TERMINAL, "the campaign has ended")
        require(data["head"] == view["base"], "the branch starts at the commissioned revision")
    elif action == "advance":
        require(not dispatcher, "only the manager integrates")
        require(view["eligible"], "campaign work is inactive")
    elif action == "incorporate":
        require(not dispatcher, "only the manager integrates")
        require(view["protected"] and not view["holds"] and view["state"] in ("active", "consolidating"), "campaign work is inactive")
    for name in NEEDS[action]:
        require(seen.get(name) is True, WHY[name])
    return after


def standing(head, parent, *, edits, conflict, on_head, on_mainline, kept):
    """What one workspace needs before its next catch-up."""
    if conflict:
        return "conflict"
    if edits:
        return "edits"
    if parent == head:
        return "current"
    return "behind" if on_head or on_mainline or kept else "private work"
