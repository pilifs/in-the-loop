"""Only synthetic sessions. The automatic example has no input for a real address or key."""
from __future__ import annotations

from factory.rules.pair_dispatch import require
from factory.services.dispatch_delivery import Deliveries
from factory.services import dispatch_signing
from factory.services.dispatch_lab import ADVISOR, rehearsal
from factory.services.dispatch_routes import offer, relay_offers
from factory.services.dispatch_terminal import progress, review


def walkthrough(*, interactive=False, test_key=None, packet_path=None):
    """Same review, one-use approval and reader as the terminal, with a disposable signer."""
    require(interactive or (test_key is None and packet_path is None), "the automatic demo takes no input")
    if interactive:
        dispatch_signing.terminal()
    lines = []
    show = print if interactive else lines.append
    show("REHEARSAL · fictional recipients, temporary signature, live delivery off")
    public = None
    if test_key is not None:
        public = dispatch_signing.rehearsal_public(test_key)
    with rehearsal(public=public) as lab:
        desk = Deliveries(lab.dispatch)
        draft = (lab.dispatch.draft(packet_path, ADVISOR, lab.actors[ADVISOR])
                 if packet_path is not None else lab.draft())
        if interactive:
            dispatch_signing.terminal()
            def sign(payload):
                dispatch_signing.terminal()
                if test_key is None:
                    return lab.sign(payload)
                return dispatch_signing.ssh_sign(payload, test_key, lab.dispatch.verifier)
            batch = review(lab.dispatch, draft, sign)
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
            require(notice["to"], "simulation needs a unique Claude recipient")
            desk.finish(notice["delivery"], "accepted", relay=actor)
        show(f"Simulated notices · {len(queue)} Codex · {len(offered)} through the Claude advisor")
        before = desk.status(batch)
        show(progress(before)[0] + " · 0 acknowledged")
        if interactive and input("Press Enter to collect, any other input cancels outstanding deliveries > "):
            lab.dispatch.close(draft)
        else:
            for i, row in enumerate(before):
                receiver = lab.actors[row["name"]]
                ref = row["delivery"]
                if row["state"] not in ("accepted", "offered") or row["availability"] != "open":
                    continue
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
