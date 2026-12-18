"""Long, stochastic Pelican studio rehearsal. No provider or kit required."""
from argparse import ArgumentParser
from collections import Counter
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
from random import Random
import resource
import secrets
import sys
from time import perf_counter

import art
import production

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine/python"))
from itl_inference import Ledger, encode, pin, require

SOURCE = "pelican-dialogue/v1"
PROPS = art.SCENE["prop"][:-1]


@dataclass(frozen=True)
class Policy:
    first: int
    support: int
    require_peer: bool


def key(turn, seat):
    return f"{turn}/{seat}"


def network(agents):
    """A parent and direct reports, with editorial feedback in both directions."""
    tiers = [[i for i, a in enumerate(agents) if a.role == role] for role in production.ROLES]
    routes = [[] for _ in agents]
    for managers, workers in zip(tiers, tiers[1:]):
        for parent, team in zip(managers, production.groups(workers, len(managers))):
            routes[parent].extend(team)
            for child in team:
                routes[child].append(parent)
    return routes


def season(h, agents, rounds, seed):
    """Turn t reads only completed t-1. A failed handoff sends no draft.

    The random word is an input to the simulator. It selects a partner, a
    proposal, whether to ask again and whether the reply arrives. There is
    no assumption that a real model could be replayed from a seed.
    """
    rng = Random(seed)
    routes = network(agents)
    h.add("studio", "assignment", SOURCE, facts=dict(seed=seed, rounds=rounds, size=len(agents),
          agents=[a.name for a in agents], props=PROPS, topic="Pip rides a bicycle", simulation=True))
    previous = []
    for t in range(rounds):
        current = []
        for i, agent in enumerate(agents):
            draw = rng.getrandbits(32)
            prop = PROPS[(draw >> 8) % len(PROPS)]
            page = (i + t) % 12 + 1
            links = [("included", "studio", "round card")]
            peer = None
            action = "propose"
            if previous:
                last, status, partner, old_page = previous[i]
                if status in ("ask", "timeout"):
                    # Ask the same worker again, preserving the question.
                    j, page = partner, old_page
                    links.append(("retry", key(t-1, i), "repeat question"))
                else:
                    j = routes[i][draw % len(routes[i])]
                if last:
                    links.append(("included", key(t-1, i), "own prior draft"))
                peer = previous[j][0]
                if peer:
                    links.append(("available", key(t-1, j), "inbox"))
                    if draw & 0x10000:
                        links.append(("selected", key(t-1, j), "opened"))
                        if draw & 0x20000:
                            links.append(("included", key(t-1, j), "draft supplied"))
                            if draw & 0x40000:
                                prop, action = peer, "adopt"
                            else:
                                action = "revise"
                        else:
                            action = "ask"
                else:
                    action = "ask"
            else:
                j = routes[i][draw % len(routes[i])]
            support = int(prop == peer and action in ("adopt", "revise")) + int(bool(previous) and prop == previous[i][0])
            gaps = {}
            if draw >> 27 == 0:
                action, prop = "timeout", None
                gaps["prop"] = "no reply"
            facts = dict(agent=agent.name, role=agent.role, turn=t, partner=j, page=page,
                         capture="complete", action=action, draw=draw, support=support,
                         supplied=any(link[2] == "draft supplied" for link in links))
            if prop:
                facts["prop"] = prop
            h.add(key(t, i), "attempt", SOURCE, facts=facts, links=links, gaps=gaps)
            current.append((prop, action, j, page))
        previous = current
        yield t


def editorial(h, policy, stop):
    """Compare fixed replies in [first, stop). Never synthesize a missing proposal."""
    size = h["studio"]["facts"]["size"]
    require(0 <= policy.first < stop <= h["studio"]["facts"]["rounds"], "invalid editorial window")
    votes = [Counter() for _ in range(12)]
    first = {}
    counts = Counter()
    for position, row in enumerate(h.rows(1 + policy.first * size)):
        if position == (stop-policy.first)*size:
            break
        r = row["facts"]
        if "prop" not in r:
            counts["missing"] += 1
        elif r["action"] == "ask" or r["support"] < policy.support or policy.require_peer and not r["supplied"]:
            counts["excluded"] += 1
        else:
            counts["selected"] += 1
            page = r["page"]
            votes[page-1][r["prop"]] += 1
            first.setdefault((page, r["prop"]), row["id"])
    require(sum(counts.values()) == (stop-policy.first)*size, "incomplete window")
    spreads = []
    for page, ballot in enumerate(votes, 1):
        # Tie break by first observed occurrence on this page.
        winner = next(iter(ballot.most_common(1)), (None, 0))[0]
        spreads.append(dict(page=page, votes=dict(ballot), prop=winner, example=first.get((page, winner))))
    return dict(policy=asdict(policy), stop=stop, counts=dict(counts), spreads=spreads)


def run(size, rounds, seed, *, history=None, binary=None):
    require(rounds >= 4 and size in production.SIZES, "use at least four rounds and a supported team size")
    agents = production.roster("mixed", "swarm", size)
    h = Ledger()
    watch = h.search("attempt", "action", "eq", "adopt")
    started = perf_counter()
    ticks = []
    for t in season(h, agents, rounds, seed):
        start = perf_counter()
        visited = watch.update()
        ticks.append(perf_counter()-start)
        require(visited == size + int(t == 0), "revisited the prefix")
        if t == 0:
            initial = watch.answer()
            first = perf_counter()-started
    recorded = perf_counter()-started
    answer = watch.answer()
    base = Policy(rounds//2, 0, False)
    branch = Policy(rounds*3//4, 1, True)
    tick = perf_counter()
    original = editorial(h, base, rounds)
    alternate = editorial(h, branch, rounds)
    replay = perf_counter()-tick
    check = perf_counter()
    if history:
        with history.open("xb") as stream:
            h.write(stream)
        with history.open("rb") as stream:
            restored = Ledger.read(stream, expected=h.revision)
        require(restored.revision == h.revision, "history changed")
        del restored
    # Cold reconstruction also rechecks every recorded draw, action and
    # handoff. Nothing from the original graph can satisfy a missing row.
    cold = Ledger()
    for _ in season(cold, agents, rounds, seed):
        pass
    require(cold.revision == h.revision, "simulation did not reproduce")
    full = cold.search("attempt", "action", "eq", "adopt").answer()
    require(answer == full, "incremental search differs from full selection")
    require(editorial(cold, base, rounds) == original and editorial(cold, branch, rounds) == alternate,
            "editorial replay differs")
    verification = perf_counter()-check
    changed = [a["page"] for a, b in zip(original["spreads"], alternate["spreads"]) if a["prop"] != b["prop"]]
    native = None
    if binary:
        with h.native(binary) as engine:
            native = engine.plan([key(rounds-2, i) for i in range(3)])
            require(all(x.startswith(str(rounds-1)+"/") for x in native["stops"]), "wrong turn reached")
    missing = sum("prop" not in row["facts"] for row in h.rows(1))
    require(len(answer["matches"]) + len(answer["excluded"]) == size * rounds and
            not answer["unknown"], "lost an action")
    del cold
    inventory_bytes = len(h.export())
    # A portable sample preserves all links for the opening two rounds.
    preview = Ledger()
    for pos, row in enumerate(h.rows()):
        if pos > size*2:
            break
        preview.add(**row)
    result = dict(schema=SOURCE, seed=seed, size=size, rounds=rounds, attempts=size*rounds,
                  revision=h.revision, initial=initial["revision"], source=os.getenv("VERIFY_SOURCE_COMMIT"),
                  first_seconds=first, capture_seconds=recorded, verification_seconds=verification,
                  p95_update_ms=1000*sorted(ticks)[int(0.95*len(ticks))], replay_seconds=replay,
                  inventory_bytes=inventory_bytes,
                  peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  adoptions=len(answer["matches"]), selection=pin(encode(answer)), native=native,
                  gaps=missing,
                  original=original, alternate=alternate, changed=changed,
                  preview=preview.revision, calls_to_models=0)
    return result, preview


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, choices=production.SIZES, default=10)
    parser.add_argument("--rounds", type=int, default=24)
    parser.add_argument("--seed", type=int, help="random when omitted, recorded in results")
    parser.add_argument("--binary", help="also ask the native lineage index about three edits")
    parser.add_argument("--history", type=Path, help="keep the entire inventory in a new file")
    parser.add_argument("--out", type=Path, help="new directory for a report and the first two turns")
    args = parser.parse_args()
    seed = secrets.randbits(64) if args.seed is None else args.seed
    result, preview = run(args.size, args.rounds, seed, history=args.history, binary=args.binary)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=False)
        (args.out / "results.json").write_text(json.dumps(result, indent=2)+"\n")
        (args.out / "preview.jsonl").write_bytes(preview.export())
    print(f"Pelican rehearsal · seed {seed} · {result['attempts']:,} simulated turns · zero model calls")
    print(f"Adopted a peer draft {result['adoptions']:,} times · {result['gaps']:,} missing replies")
    print("Pages with a different prop under the second policy", result["changed"])
    print("Verified inventory", result["revision"])


if __name__ == "__main__":
    main()
