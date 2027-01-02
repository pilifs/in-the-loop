"""One attended cover, six starts and twelve direct reads, all in a disposable dispatch installation.

    python3 lib/tools/experiment.py -- python3 -m factory.services.queue_example

No external inputs or clients. Only the four earlier charges are synthetic journal history.
"""
from __future__ import annotations

import re

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules import blanket as policy, pair_dispatch as packet, queue_scope
from factory.rules.planning_selection import reference
from factory.services import dispatch_blanket as window, dispatch_blanket_limits as limits, dispatch_groups as groups
from factory.services import dispatch_permission, queue_authority, queue_trial
from factory.services.dispatch_delivery import Deliveries
from factory.services.pair_dispatch import event, roster, slot
from factory.services.selection_ledger import utc

EARLY = {"dark", "workflow", "snapshot"}
REFERENCES = {"dark", "snapshot", "result", "example"}
TITLE = "Example inventory without a collection hook"


def _prior_answers(trial, grant, pin):
    """Seed four cancelled answers with trial signatures. Their source questions are stand-ins. Nothing was offered."""
    d = trial.d
    packet.require(type(trial) is queue_trial.Trial and d.verifier.rehearsal and d.work.root.parent == trial.top
                   and d.work.value(groups.COUNTER) == (None, 0), "expected a fresh queue rehearsal")
    names = ["Pine-W", "Pine-R"]
    seats = [s for s, _, _ in roster(d.work, names)[0]]
    serial = limits.lock(pin, "serial")
    drafts, changes = [], [itl.put(groups.COUNTER, 1, 0), itl.put(window.keep(1), pin, 0)]
    for index in range(1, 5):
        draft = key(["prior", index])
        drafts.append(draft)
        question = dict(question=draft[:32], page="appendix.md")
        request = dict(category="answer", reference=question, sensitive="no")
        body = dict(message="About the album", everybody="Read the explanation.", seats=names, expires=utc(grant["until"]),
                    sections=[dict(members=names, text=f"See appendix {index}.")])
        doc = packet.freeze(packet.canonical(body), scope=d.scope, occurrence=draft, author="Sketch", seats=seats)
        group = dict(number=1, index=index, windows=dict(zip(names, [8, 9])), pages=[], requests=[request],
                     checked=dict(sections=[policy.describe(request, seats)]))
        doc.update(origin=grant["origin"], group=group)
        data = dict(scope=d.scope, author=grant["origin"]["owner"], document=d.vault.save(packet.canonical(doc)))
        changes.extend([event(trial.advisor, "DispatchDraft", draft, data), itl.put(slot(draft), "open", 0)])
        terms = dict(grant=pin, at=grant["start"], until=grant["until"], hold=grant["hold"])
        message = dict(packet.select(doc, grant["until"]), blanket=terms)
        raw = packet.canonical(message)
        proof = dispatch_permission.sign_selection(d, grant, window.BlanketKey, raw)
        facts = dict(draft=draft, manifest=d.vault.save(raw), proof=d.vault.save(proof), channel="rehearsal", grant=pin)
        batch = key(["approval", draft, facts["manifest"]])
        changes.extend([itl.put(serial, index, index-1), itl.put(slot(draft), batch, 1),
                        event(trial.advisor, policy.APPROVAL, batch, facts, draft)])
        for seat in message["recipients"]:
            delivery = seat["delivery"]
            fields = dict(batch=batch, owner=seat["owner"], manifest=facts["manifest"], route=seat["route"])
            changes.extend([itl.issue(delivery, "DispatchDelivery", 1, "dispatch/" + delivery, fields,
                                      actor=trial.advisor, inputs=[batch], expect=0),
                            itl.answer(delivery, "pending", states=["recorded"])])
    group = dict(number=1, refs=drafts, origin=grant["origin"], scope=d.scope, single=False, yours=[])
    data = dict(scope=d.scope, document=d.vault.save(packet.canonical(group)))
    d.work.apply(*changes, event(trial.advisor, "DispatchGroup", groups.group_id(1), data))
    for draft in drafts:
        d.close(draft)
    prior = list(limits.approvals(d, pin))
    assert len(prior) == 4 and all(Deliveries(d).manifest(batch) == doc for batch, doc in prior)


def _cover(trial):
    lines = ["# Inventory collection", "", "Batch factory/inventory · Edition 1", "", "## Selection", "",
             "| Handoff ID | Home domain | Edition | Absolute Markdown file path | Preferred pair | Dependencies |",
             "| --- | --- | --- | --- | --- | --- |"]
    members = dict(catalog="Pine", dark="Cedar", workflow="Elm", snapshot="Fir", result="Juniper", example="Oak")
    digests = {}
    for name, team in members.items():
        member, edition = "factory/" + name, 2 if name == "catalog" else 1
        text = (f"Count the {name} pages in the fictional album. Check it twice.\n"
                "Preview quick checks with the approved timing history. Stop for Filip on missing authority.\n"
                "## References\n- /invented/album/pictures.md\n- /invented/album/chapters.md")
        if name in REFERENCES:
            text += "\n" + queue_scope.REFERENCE
        title = TITLE if name == "example" else name.capitalize() + " inventory"
        dep = "Fixtures now. Final check after factory/catalog e2." if name in EARLY else "Independent"
        page = trial.page(member, edition, title=title, body=text)
        contents = page.read_text().replace("Test / peer", team + " / peer")
        contents = contents.replace("- Preferred pair", "- Source — Filip’s album report\n- Preferred pair")
        assert "- Source —" in contents
        page.write_text(contents.replace("Dependencies — Independent", "Dependencies — " + dep))
        digests[member] = packet.digest(page.read_bytes())
        lines.append(f"| {member} | factory | e{edition} | {page} | {team} / peer | {dep} |")
    cover = trial.root / "domains/factory/handoffs/batches/inventory.md"
    cover.parent.mkdir()
    cover.write_text("\n".join(lines) + "\n")
    return cover, digests


def _run(trial, *args, seat=None):
    result = trial.cli(*args, seat=seat)
    assert result.returncode == 0, f"{args[0]} failed in the trial"
    return result.stdout


def _receipt(output):
    return re.findall(r"Receipt ([a-f0-9]{64})", output)[-1]


def _mail(trial, name):
    from factory.services import dispatch_recipient, pair_inbox
    from factory.services.pairs import Pairs

    room = Pairs(trial.top / "git", work=trial.d.work, actor=trial.actors[name])

    def fetch(owner, cursor, left):
        return dispatch_recipient.mailbox(Deliveries(trial.d), owner.actor, cursor=cursor)

    return pair_inbox.mailbox(room, fetch=fetch)


def _read(trial, receipt, row, batch):
    name = row["id"].split("/")[1]
    if name in EARLY:
        assert row["waits"] == ["factory/catalog"]
        try:
            trial.desk.complete(reference(row), key(["early", name]))
        except Problem as error:
            assert "prerequisite" in str(error)
        else:
            raise AssertionError("premature completion")
    message = Deliveries(trial.d).manifest(batch)
    part, = message["group"]["checked"]["sections"]
    assert part["source"] == "queue " + row["queues"][0] and part["selection"] == receipt
    assert len(message["recipients"]) == 2
    for seat in message["recipients"]:
        mail = _mail(trial, seat["name"])
        assert mail["collection"] and mail["dispatch"]["available"] == 1 and "queue" not in mail
        text = _run(trial, "read", "--next", seat=seat["name"])
        assert all(word in text for word in ("Filip selected", "main:18 assigned it", receipt, seat["delivery"], part["round"]))
        assert name not in REFERENCES or queue_scope.REFERENCE in text
        assert name != "example" or "# " + TITLE in text
        note = trial.d.work.show(key(["receipt", seat["delivery"], "read"]))["event"]
        assert note["actor"] == trial.actors[seat["name"]]
    print(row["queues"][0], row["id"], row["assignment"], "· both read ·", "final waits for catalog e2" if name in EARLY else "independent")


def main():
    import experiment
    experiment.require()
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    with queue_trial.rehearsal(count=14, busy=("Pine",)) as trial:
        baseline = _receipt(_run(trial, "queue", "--intake-only", "e1", trial.page("factory/baseline")))
        plan = dict(status="accepted", reason="distinct", objective="baseline", assignment="Birch")
        book = trial.book(trial.desk.decide(baseline, {"factory/baseline": plan}))
        _run(trial, "open", "--blanket", "--list", book, "--hours", 12, "--rounds", 3, "--collect-decisions")
        grant, pin = window.current(trial.d)
        assert grant["list"] == book and grant["limits"]["messages"] == 60 and grant["additions"] == trial.gate.context
        assert all(trial.d.work.value(pairing.active(name))[0] for name in ("Pine-W", "Pine-R"))
        _prior_answers(trial, grant, pin)
        cover, digests = _cover(trial)
        receipt = _receipt(_run(trial, "queue", "e1", cover))
        repeat = _run(trial, "queue", "e1", cover)
        assert _receipt(repeat) == receipt and "Enter passphrase" not in repeat
        serial = limits.lock(pin, "serial")
        assert trial.d.work.value(serial) == (4, 4)
        pending = _run(trial, "queue-status", "--mailbox", seat="Sketch")
        assert receipt in pending and "6 members" in pending and "check overlap" in pending
        assert _mail(trial, "Sketch")["queue"] == dict(selections=1, members=6, undecided=1)
        assert trial.cli("queue-status", "--mailbox", seat="Birch-W").returncode != 0
        result = _run(trial, "assign", receipt, seat="Sketch")
        assert "No pending assignment receipts" in _run(trial, "queue-status", "--mailbox", seat="Sketch")
        assert _mail(trial, "Sketch")["queue"]["members"] == 0
        assert "10/60 signed" in result and "50 remaining" in result
        state, _ = trial.desk.log.read()
        chosen = state.receipts[receipt]
        assert len(chosen["covers"]) == 1 and {m["id"]: m["sha256"] for m in chosen["members"]} == digests
        assert all(m["requiredEditions"] == {"factory/catalog": 2} for m in chosen["members"] if m["id"].split("/")[1] in EARLY)
        rows = state.report(receipt)
        assert len(rows) == 6 and all(row["status"] == "accepted" and row["assignment"] != "Pine" for row in rows)
        assert len({row["assignment"] for row in rows}) == 6 and not list(trial.d.work.events(kind="DispatchReceipt"))
        starts = {row["id"]: trial.d.work.value(queue_authority.once(row["queues"][0]))[0] for row in rows}
        assert len(set(starts.values())) == 6 and all(starts.values())
        for row in rows:
            _read(trial, receipt, row, starts[row["id"]])
        trial.reopen()
        retry = _run(trial, "assign", receipt, seat="Sketch")
        after, _ = trial.desk.log.read()
        assert after.number == state.number == 7 and len(after.requests) == 1 and not after.completed
        assert all(trial.d.work.value(queue_authority.once(r["queues"][0]))[0] == starts[r["id"]] for r in rows)
        assert window.current(trial.d) == (grant, pin) and trial.d.work.value(serial) == (10, 10) and "50 remaining" in retry
        assert [r["event"]["data"]["result"] for r in trial.d.work.events(kind="DispatchReceipt")] == ["read"] * 12
        print("One selection · six starts · twelve reads · no extra approval or charge on retry · 50 of 60 remaining")


if __name__ == "__main__":
    main()
