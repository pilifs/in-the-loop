"""Replay the watcher's handovers in journal order. State carries only decisions and open dependencies."""
from collections import Counter
import re
import sys

import handover_policy
from . import digest, encode, files

HISTORY = "factory-session-history/v1"
SNAPSHOT = "factory-session-snapshot/v1"
BASE = dict(threshold=None, phase="review", at=1, allow=[])
PHASES = ("domain", "review")
OUTCOMES = ("preserved", "intended", "unexpected", "dependent", "unknown")
SHA = re.compile("[0-9a-f]{64}")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,159}")


def validate(history):
    hashes = history["eventSha256"]
    if (history["schema"] != HISTORY or not re.fullmatch("[0-9a-f]{40}", history["revision"])
            or not hashes or not all(SHA.fullmatch(h) for h in hashes)):
        raise ValueError("invalid session history")
    last = 0
    for item in history["starts"]:
        pos = item["sequence"]
        if (type(pos) is not int or not last < pos <= len(hashes) or hashes[pos - 1] != item["sha256"]
                or not NAME.fullmatch(item["run"]) or not NAME.fullmatch(item["brief"])
                or not SHA.fullmatch(item["session"]) or "forkOf" in item and not SHA.fullmatch(item["forkOf"])
                or not item["time"] or not item["locator"]
                or item["phase"] not in (*PHASES, "generate", "setup", "final", None)):
            raise ValueError(f"invalid start or journal order at event {pos}")
        last = pos
        hand = item["handover"]
        if hand is None:
            continue
        context = hand["contextTokens"]
        if (hand["setting"] not in ("off", "new", "compact")
                or hand["did"] not in ("new-session", "nothing", "compact-first")
                or type(hand["threshold"]) is not int or hand["threshold"] < 1000
                or type(hand["compactedSince"]) is not bool or not SHA.fullmatch(hand["session"])
                or (context is not None and (type(context) is not int or context < 0 or hand["compactedSince"]))
                or (hand["setting"] == "off" and (context is not None or hand["compactedSince"]))
                or item["phase"] not in (*PHASES, None)):
            raise ValueError(f"invalid handover at event {pos}")
        if not item.get("override") and (hand["did"] == "new-session") == (hand["session"] == item["session"]):
            raise ValueError(f"recorded session contradicts its handover at event {pos}")


def selected(item, policy):
    return (policy["threshold"] is not None and item["sequence"] >= policy["at"]
            and item["phase"] in PHASES and policy["phase"] in ("all", item["phase"]))


def check_policy(policy, starts, through):
    threshold = policy["threshold"]
    if threshold is None:
        if encode(policy) != encode(BASE):
            raise ValueError("a change needs --threshold")
        return
    if (type(threshold) is not int or threshold < 1000 or type(policy["at"]) is not int
            or policy["phase"] not in (*PHASES, "all") or policy["allow"] not in ([], ["review"], ["domain"], ["all"])):
        raise ValueError("choose a threshold of at least 1000 tokens and a valid phase")
    if not any(selected(s, policy) and s["sequence"] <= through and policy["at"] in (1, s["sequence"])
               and s["handover"] and not s.get("override") for s in starts):
        raise ValueError("choose a recorded handover for this phase within the selected range")


def action(hand, threshold):
    return handover_policy.handover_decision(hand["setting"], hand["contextTokens"], threshold,
                                              hand["compactedSince"])[0]


def baseline(item):
    hand = item["handover"]
    if hand is not None and not item.get("override") and action(hand, hand["threshold"]) != hand["did"]:
        raise ValueError(f"watcher handover differs at event {item['sequence']}")


def transition(state, item, policy):
    """Apply one start. Never read a later measurement on a branch with a changed input."""
    seq, hand = item["sequence"], item["handover"]
    blocked = state["blocked"]
    brief, session = "brief/" + item["brief"], "session/" + item["session"]
    inputs = [brief, session]
    if hand:
        inputs.append("session/" + hand["session"])
    if item.get("forkOf"):
        inputs.append("session/" + item["forkOf"])
    prior = min((blocked[key] for key in inputs if key in blocked), default=None)
    row = dict(sequence=seq, outcome="unknown", proposed=None, blockedBy=None, via=None, reason=None)
    if prior:
        row.update(outcome="dependent", blockedBy=prior[0], via=prior[1],
                   reason="Earlier work on this session or brief needs a fresh observation")
    elif hand is None:
        row["reason"] = "No handover recorded"
    elif item.get("override"):
        row["reason"] = "The dispatcher may override this handover"
    else:
        threshold = policy["threshold"] if selected(item, policy) else hand["threshold"]
        row["proposed"] = action(hand, threshold)
        if row["proposed"] == hand["did"]:
            row["outcome"] = "preserved"
            if hand["compactedSince"]:
                row["reason"] = "Already compacted after the last model call"
            elif hand["setting"] == "off":
                row["reason"] = "Handover disabled"
            elif hand["contextTokens"] is None:
                row["reason"] = "No measurement available, so the watcher takes no action"
            elif item["phase"] is None:
                row["reason"] = "No phase label, outside the proposed rule"
        else:
            allowed = policy["allow"]
            row.update(outcome="intended" if "all" in allowed or item["phase"] in allowed else "unexpected",
                       reason="The proposed handover changes the context of this start")
    if prior or row["outcome"] in ("intended", "unexpected") or (item.get("override") and selected(item, policy)):
        origin = [prior[0] if prior else seq, seq]
        blocked[brief] = blocked[session] = origin
        # Changing away from a fresh start can also write the original session.
        # A fork only reads its parent and writes the child.
        if hand and not item.get("forkOf"):
            blocked["session/" + hand["session"]] = origin
    state["decisions"].append(row)


def prefix(history, through):
    return digest(encode([HISTORY, history["eventSha256"][:through],
                          [s for s in history["starts"] if s["sequence"] <= through]]))


def version():
    return dict(engine=files.source_digest(sys.modules[__name__]), rule=files.source_digest(handover_policy))


def restore(history, checkpoint, policy, through, code):
    pos = checkpoint["through"]
    if (checkpoint["schema"] != SNAPSHOT or checkpoint["code"] != code
            or type(pos) is not int or not 0 < pos <= through
            or checkpoint["prefixSha256"] != prefix(history, pos)):
        raise ValueError("snapshot has incompatible rules, journal prefix or position")
    old = checkpoint["policy"]
    if encode(old) != encode(policy) and not (encode(old) == encode(BASE) and policy["at"] > pos):
        raise ValueError("policy change reaches behind the snapshot, replay from an earlier point")
    state = checkpoint["state"]
    positions = [s["sequence"] for s in history["starts"] if s["sequence"] <= pos]
    if (checkpoint["stateSha256"] != digest(encode(state))
            or [row["sequence"] for row in state["decisions"]] != positions):
        raise ValueError("snapshot state or decision range differs")
    return pos, dict(blocked=dict(state["blocked"]), decisions=list(state["decisions"]))


def replay(history, policy, through, checkpoint=None):
    if type(through) is not int or not 0 < through <= len(history["eventSha256"]):
        raise ValueError("choose a position in the journal")
    check_policy(policy, history["starts"], through)
    code = version()
    pos, state = restore(history, checkpoint, policy, through, code) if checkpoint else (0, dict(blocked={}, decisions=[]))
    starts = [s for s in history["starts"] if pos < s["sequence"] <= through]
    for item in starts:
        baseline(item)
    for item in starts:
        transition(state, item, policy)
    return dict(schema=SNAPSHOT, through=through, prefixSha256=prefix(history, through),
                code=code, policy=policy, state=state, stateSha256=digest(encode(state)))


def report(history, sha, snapshot):
    # Rebuild this projection from inputs and decisions, even on a warm restore.
    starts = [s for s in history["starts"] if s["sequence"] <= snapshot["through"]]
    rows = [dict(s, **d) for s, d in zip(starts, snapshot["state"]["decisions"], strict=True)]
    counts = Counter(r["outcome"] for r in rows)
    changed = [r for r in rows if r["outcome"] in ("intended", "unexpected")]
    hands = [r for r in rows if r["handover"] and not r.get("override")]
    summary = {k: counts[k] for k in OUTCOMES}
    summary.update(total=len(rows), first=changed[0]["sequence"] if changed else None,
                   matched=len(hands), unlabelled=sum(r["phase"] is None for r in hands),
                   measured=sum(r["handover"]["contextTokens"] is not None for r in hands),
                   compacted=sum(r["handover"]["compactedSince"] for r in hands),
                   missing=sum(r["handover"] is None for r in rows),
                   withheld=sum(r["outcome"] == "dependent" for r in hands))
    return dict(schema="factory-session-review/v1", historySha256=sha, revision=history["revision"],
                rows=rows, summary=summary, **{k: snapshot[k] for k in ("code", "through", "stateSha256", "policy")})
