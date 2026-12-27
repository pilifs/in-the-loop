"""Synthetic scope changes. Never read live reports, inboxes or real workspaces."""
from factory.rules import pair_mailbox as contract, pair_receive, pair_updates, pairs

WATCH = [pair_receive, contract, pair_updates, pairs]


def history():
    return iter(())  # Ordinary peer histories and identities are private.


def answer(given):
    people = (("w", "worker", "Birch"), ("r", "reviewer", "Cedar"))
    events = [pairs.Fact(n, who, "PairAssigned", who, actor=who, seat=seat, role=role, team="wood", round="one")
              for n, (who, role, seat) in enumerate(people, 1)]
    bindings = tuple(pairs.Binding(who, True, 1, who, active_generation=1) for who, _, _ in people)
    writer = pairs.Writer("d"*40, "e"*40, tuple(pairs.Inclusion(rev, "outside") for rev in given["candidates"]))
    reader = contract.Recipient("example", "r", "r", 1)
    previous, results = None, []
    for n, (owner, state, candidate) in enumerate(given["reports"], 3):
        events.append(pairs.Fact(n, str(n), "PairHandoff", owner, actor=owner, state=state,
                                 phase="first", base="a"*40, revision=given["candidates"][candidate], report=True))
        cut = pairs.Journal(reader.repository, str(n), n, tuple(events), bindings)
        shown, stamp, gaps = pair_receive.describe(reader, cut, writer, {})
        results.append([shown["review"]["state"], shown["next"], previous != stamp, gaps])
        previous = stamp
    return results
