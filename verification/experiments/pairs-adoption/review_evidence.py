"""Check the five saved Pairs rehearsals against one inventory and the local client sources."""
from factory.base.problem import Problem
from factory.clients import agent_client
from factory.rules.pair_dispatch import canonical, decode, digest
from factory.services.dispatch_files import read_file

COMMON = ("CLAUDE.md", "llm-dlc/operating-notes.md", ".claude/skills/pairs/SKILL.md")
CLIENTS = {"codex": (), "claude": (".claude/settings.json",),
           "agy": ("GEMINI.md", ".agents/hooks.json", ".agents/skills.json")}


def outcomes(events):
    """The reviewed controls. Preserve both producers, including the previous reader's known limitation."""
    for client in CLIENTS:
        yield client, dict(client=client, roles=["worker", "reviewer", "advisor", "actions", "log", "watcher"],
                           recipients=["Check-worker", "Check-reviewer"], counts=events,
                           peerCuts=[dict(assignments=17, advice=2, receipts=0, review="no-current-handoff",
                                          inclusion="unreported", outgoingMatches=True),
                                     dict(assignments=17, advice=1, receipts=4, review="no-current-handoff",
                                          inclusion="unreported", outgoingMatches=None),
                                     dict(assignments=17, advice=2, receipts=4, review="no-current-handoff",
                                          inclusion="unreported", outgoingMatches=None),
                                     dict(assignments=17, advice=0, receipts=4, review="unmatched",
                                          inclusion="outside", outgoingMatches=None),
                                     dict(assignments=16, advice=0, receipts=4, review="unknown",
                                          inclusion="accepted", outgoingMatches=None)],
                           ownerDifferences=[dict(active=1, closedEditors=0, unboundDeliveries=1),
                                             dict(active=0, closedEditors=1, unboundDeliveries=1),
                                             dict(active=0, closedEditors=0, unboundDeliveries=1)],
                           reviews=2, inclusion="accepted", followUps=3, interruptedMoves=1, lostCloseReplies=1)
    history = dict(deliveries=6, holds=2, receipts=15, settled=4, surviving=1, blockedPairs=1, endedUnoffered=2,
                   fixedCuts=[dict(deliveries=6, receipts=8, holds=2), dict(deliveries=6, receipts=15, holds=1)])
    yield "history", dict(histories=dict(previous=dict(history, previousReader="identical"),
                                         candidate=dict(history, previousReader="standing refused, blanket wording stale")))
    burst = dict(clients=sorted(CLIENTS), recipients=12, recovered=12, receipts=24, pending=0, holds=6)
    yield "burst", dict(histories=dict(previous=burst, candidate=burst))


def rehearsals(folder, pins, expected, events):
    hashes = pins["artifacts"]
    common = dict(revision=pins["revision"], inventorySha256=expected, previous=hashes["previous"],
                  candidate=hashes["candidate"], itl=[hashes["user"], hashes["protected"]])
    results = {}
    for name, outcome in outcomes(events):
        if name not in CLIENTS:
            outcome["recovery"] = hashes["recovery"]
        try:
            raw = read_file(folder / (name + ".json"), 65536, private=True)
            actual = canonical(decode(raw))
        except (Problem, ValueError, RecursionError):
            raise ValueError(f"missing or unreadable private result for {name}") from None
        # Compare JSON types too. True is not a count of one.
        if actual != canonical(dict(common, **outcome)):
            raise ValueError(f"{name} result disagrees with the pinned inputs or expected outcomes")
        results[name] = digest(raw)
    return results


def sources(root, client, pins, answer):
    """The adapter checks these files. The inventory separately pins role pages, guides and the alias."""
    if answer["client"] != client or answer["root"] != str(root) or answer["problems"] != []:
        raise ValueError(f"check the {client} instruction sources in the selected checkout")
    paths = {row["path"]: row["sha256"] for row in answer["sources"]}
    if len(paths) != len(answer["sources"]):
        raise ValueError(f"ambiguous {client} source list")
    for name in COMMON + CLIENTS[client]:
        if paths.get(str(root / name)) != pins[name]:
            raise ValueError(f"{client} source missing or changed at {name}")
    skill = answer["skills"]["pairs"]
    if skill["userOnly"] is not False or client != "claude" and skill["linked"] is not True:
        raise ValueError(f"check the {client} Pairs skill")
    if client == "codex":
        if (skill.get("listed") is not True or skill.get("codexUserOnly") or
                any(answer["delivered"][part] is not True for part in ("first", "last"))):
            raise ValueError("Codex prompt markers or Pairs listing unconfirmed")
        if answer.get("projectTextMatches") is not True:
            raise ValueError("complete CLAUDE.md unconfirmed in the local Codex prompt")
        return "complete local CLAUDE.md and Pairs listing"
    if (answer["verification"] != "sources-only" or "delivered" in answer
            or "projectTextMatches" in answer or "listed" in skill):
        raise ValueError(f"unexpected {client} prompt evidence")
    if client == "agy":
        data = (root / ".agents/skills.json").read_bytes()
        excluded = decode(data)["exclude"]
        if digest(data) != pins[".agents/skills.json"] or not isinstance(excluded, list) or "pairs" in excluded:
            raise ValueError("check the Antigravity skill exclusions")
    return "sources only"


def review(root, folder, pins, expected, events):
    results = rehearsals(folder, pins, expected, events)
    clients = {}
    for client, check in (("claude", agent_client.instructions_claude), ("agy", agent_client.instructions_agy),
                          ("codex", agent_client.instructions)):
        try:
            clients[client] = sources(root, client, pins["sources"], check(root))
        except (Problem, KeyError, TypeError, AttributeError, OSError):
            raise ValueError(f"incomplete instruction evidence for {client}") from None
    return dict(rehearsals=results, clients=clients, scope="disposable results and local checkout only")
