"""CAM-06 decisions on plain values. No Git, journal, clock or writer."""
from factory.base.refs import full_sha, key
from factory.rules.campaign_integration import SETTLED
from factory.rules.campaigns import require

# Refusals that the same frozen inputs would meet again, and an attempt that the writer has ended. Any other one can be repeated.
FINAL = ("checks", "owner", "parent", "published", "ended")


def attempt(document):
    """What one attempt is about. CAM-05's submission ID already binds the freeze, the verdict, the checks and the manager's tenure.
    Its digest is the evidence of what was sent, and the writer's own name for the attempt."""
    fields = {name: document[name] for name in ("submission", "freeze", "expectedBase", "revision")}
    if "grant" in document:  # Previous receipts keep their original identity.
        fields["grant"] = document["grant"]
    return fields


def answered(sent, receipt):
    """Whether the writer's receipt is about exactly the attempt that was recorded before it was sent."""
    return (receipt["submission"], receipt["attempt"], receipt["before"], receipt["candidate"], receipt["evidence"]["campaignReturn"]["freeze"]) == (
        sent["submission"], key(sent), sent["expectedBase"], sent["revision"], sent["freeze"])


def coverage(commits, contributions, automatic):
    """Account for every commit that the line would get. COMMITS has [ID, *parents], CONTRIBUTIONS the commits of each accepted
    contribution by its task, AUTOMATIC the merges that Git makes in exactly the same way without anybody's edit."""
    found = {}
    for commit, *parents in commits:
        if tasks := sorted({task for task, own in contributions if commit in own}):
            found[commit] = tasks
        else:
            require(len(parents) == 2 and commit in automatic, f"nobody has reviewed what {commit[:12]} changes")
            found[commit] = "automatic merge"
    require(found, "the return brings nothing")
    return found


def complete(document):
    """Every required outcome has its accepted contribution, and nothing was put aside without a word."""
    missing = sorted(document["required"].keys() - document["members"].keys())
    require(not missing, "missing required outcome " + ", ".join(missing[:1]))
    require(document["included"] == sorted(key(r) for r in document["members"].values()), "the included receipts changed")
    full_sha(document["revision"])


def disposition(reply, landed, *, current, refusals=(), withdrawn=False):
    """What became of the attempt for one freeze. REPLY is CAM-05's last observation, or None if nothing was sent.
    LANDED says whether the writer has its receipt, CURRENT whether its inputs could still be admitted."""
    if landed:
        require(reply in ("unknown", "accepted"), "the line has a return that was settled otherwise. Investigate before anything else")
        return "accepted"
    require(reply != "accepted", "the writer has no receipt of a return that was accepted. Investigate before anything else")
    if reply is None:
        # The writer asks for the record that precedes every request, under the lock that the caller holds now. So nothing has
        # got through, and writing this down closes the way for good. While it could still be sent that is a decision, no finding.
        require(withdrawn or not current, "this return can still be sent. Submit it or withdraw it")
        return "never-sent"
    if reply in SETTLED:
        return reply
    return "refused" if withdrawn or not current or any(why in FINAL for why in refusals) else "unknown"
