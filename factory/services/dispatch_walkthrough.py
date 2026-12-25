"""Only synthetic sessions. The automatic example has no input for a real address or key."""
from __future__ import annotations

from factory.rules.pair_dispatch import require
from .dispatch_delivery import Deliveries
from .dispatch_lab import ADVISOR, rehearsal
from .dispatch_routes import offer, relay_offers
from .dispatch_terminal import progress, review


def walkthrough(*, interactive=False):
    """Same review, one-use approval and reader as the terminal, with a disposable signer."""
    lines = []
    show = print if interactive else lines.append
    show("REHEARSAL · fictional recipients, temporary signature, live delivery off")
    with rehearsal() as lab:
        desk = Deliveries(lab.dispatch)
        draft = lab.draft()
        if interactive:
            batch = review(lab.dispatch, draft, lab.sign)
        else:
            replies = iter(["", "", "30", "approve 16"])
            batch = review(lab.dispatch, draft, lab.sign, ask=lambda _: next(replies), show=show)
        show("Approved batch " + batch)
        # A deliberately small, in-memory substitute for the three clients.
        queue = {}
        def submit(argv):
            require(argv[:3] == ["codex", "queue", "--thread"] and argv[4] == "--message")
            require(argv[3] not in queue, "duplicate client invocation")
            queue[argv[3]] = argv[5]
            return True
        for line in offer(desk, batch, submit):
            show(line)
        actor = lab.actors[ADVISOR]
        offered = relay_offers(desk, actor, batch)
        for notice in offered:
            desk.finish(notice["delivery"], "accepted", relay=actor)
        show(f"Simulated notices · {len(queue)} Codex · {len(offered)} through the Claude advisor")
        before = desk.status(batch)
        show(progress(before)[0] + " · 0 acknowledged")
        if interactive and input("Enter to collect, or type cancel to revoke outstanding deliveries > ") == "cancel":
            lab.dispatch.close(draft)
        else:
            for i, row in enumerate(before):
                receiver = lab.actors[row["name"]]
                ref = row["delivery"]
                if row["route"] == "queue":
                    require(ref in queue[receiver["id"]], "notice went to the wrong session")
                if row["route"] == "relay":
                    require(any(x["name"] == row["name"] and ref in x["notice"] for x in offered),
                            "relay target mismatch")
                text = desk.read(ref, receiver)
                if i == 0:
                    show("First recipient's verified copy\n" + text)
                desk.read(ref, receiver, acknowledge=True)
        show("\n".join(progress(desk.status(batch))))
    show("Rehearsal closed. No live sends.")
    return lines
