"""Use the client with the real program in throwaway repositories.

Run by `cargo test -p itl --test work`, which passes the program to check.
"""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

from itl_work import (ACTIVATE, PAUSE, Conflict, Invalid, Refused, Unavailable, Unrecorded, Work,
                      answer, claim, cover, issue, put, record, release, renew, retry, settle)


def raises(kind, act, reason=None):
    try:
        act()
    except kind as error:
        assert reason in (None, getattr(error, "reason", str(error))) or reason in str(error), error
        return error
    raise AssertionError(f"expected {kind.__name__}")


def check(program, base):
    os.environ["XDG_STATE_HOME"] = str(base / "state")

    def repository(name):
        # Two linked checkouts, as `git worktree add` leaves them.
        root = base / name
        (root / "one/.git/worktrees/two").mkdir(parents=True)
        (root / "one/.git/worktrees/two/commondir").write_text("../..\n")
        (root / "two/inside").mkdir(parents=True)
        (root / "two/.git").write_text(f"gitdir: {root}/one/.git/worktrees/two\n")
        return root

    def itl(where, *args):
        done = subprocess.run([program, "work", *args], cwd=where, capture_output=True, text=True)
        return done.returncode, done.stdout, done.stderr

    # Both checkouts create the journal at once and get the same one.
    main = repository("main")
    one, two = Work(main / "one", program=program, by="me"), Work(main / "two/inside", program=program, by="me")
    raises(Unavailable, one.status, "itl work init")
    with ThreadPoolExecutor(4) as pool:
        made = list(pool.map(lambda place: itl(main / place, "init"), ["one", "two/inside"] * 2))
    assert {code for code, _, _ in made} == {0}, made
    assert len({text.split('"path"')[1] for _, text, _ in made}) == 1 and sum('"new":true' in text for _, text, _ in made) == 1, made

    # Unselected commands share a generation with the next selection.
    # Retried work can be pending even though somebody already tried it.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "work"))
    import ledger_load

    target = repository("comparison") / "one"
    assert itl(target, "init")[0] == 0
    destination = Work(target, program=program)
    with ledger_load.Ledger(":memory:") as ledger:
        for name, selected in (("preview", False), ("first", True), ("second", True)):
            ledger.issue("repo", name, "Run", "item", {}, [], select=selected)
        event = ledger.fact("repo", "Note", "item", "cause", {"run": "r"}, ["worker"])
        for now in (1, 3):
            lease = ledger.claim("worker", seconds=10, now=now)
            assert ledger.settle(lease, "blocked", {"reason": "fixture"}, now=now + 1)
            assert ledger.retry(event["id"], "worker")
        # Split the first claim from its settlement and the second from its retry.
        with patch.object(ledger_load, "BATCH", 1):
            names = ledger_load.load(ledger, destination)
        assert destination.status()["requests"] == 8
        compared = ledger_load.compare(ledger, destination, names)
        assert compared["lookup by run"]["checked"] == 1
        assert not any(row["different"] for row in compared.values()), compared

    # Every change, seen from the other checkout. Text and numbers survive as they are.
    data = {"é": ["😀\u2028\0", 1.0, 1, -0.0, 5e-324, 2**63 - 1], "none": None}
    changes = (record("e", "Note", "run/a", data, keys={"run": "a"}, latest=True, consumers=["c", {"name": "late", "after": 3600}]),
               issue("x", "Run", "run/a", consumers=["launch"], expect=0), put("mark", 1, 0))
    first = one.apply(*changes, id="first")
    two.apply(put("mark", 2, 1))
    # A repeat says what the first reply said, also after somebody else's change.
    assert one.apply(*changes, id="first") == {**first, "repeated": True} and not first["repeated"]
    assert repr(two.show("e")["event"]["data"]) == repr(dict(sorted(data.items())))
    held = two.one(claim("c", 60), id="k")
    assert [w["event"]["id"] for w in held["work"]] == ["e"] and two.one(claim("late", 60))["work"] == []
    assert one.one(claim("c", 60))["work"] == []
    one.apply(renew("c", ["e"], "k", 90), settle("c", "e", "k", "blocked", {"why": "é"}))
    one.apply(retry("c", "e"), cover("late", "e"), answer("x", "started", states=["recorded"]), put("cursor", [1], 0))
    assert two.one(release("c", "e", two.one(claim("c", 60), id="k2")["claim"]))["changed"]
    assert one.value("cursor") == ([1], 1) and one.value("none") == (None, 0)
    assert [e["event"]["id"] for e in one.events(run="a")] == ["e"] == [e["event"]["id"] for e in one.events(consumer="c", state="pending")]
    assert [e["event"]["id"] for e in one.events(command_state="started")] == ["x"]
    assert [(i["item"], i["generation"], i["latest"]["event"]["id"]) for i in one.items("run/")] == [("run/a", 1, "e")]

    # Every refusal has its own class, and none of them records anything.
    head = one.status()["head"]
    raises(Conflict, lambda: one.apply(PAUSE, id="k"))
    raises(Conflict, lambda: one.apply(record("e", "Note", "run/a", {"other": 1})))
    raises(Invalid, lambda: one.apply(put("n", 2**63, 0)), "64-bit")
    raises(Invalid, lambda: one.apply(put("n", "\ud800", 0)))
    raises(Invalid, lambda: one.apply({"claim": {"consumer": "c", "seconds": 1, "extra": 1}}), "extra")
    raises(Refused, lambda: one.apply(settle("c", "e", "k", "done")), "leaseLost")
    raises(Refused, lambda: one.apply(put("cursor", 2, 0)), "generationMoved")
    raises(Refused, lambda: one.apply(put("cursor", 2, 1), answer("x", "started", 1, states=["recorded"])), "stateMoved")
    raises(Refused, lambda: one.apply(PAUSE, expect="0" * 64), "headMoved")
    assert one.show("missing") is None and one.status()["head"] == head and one.value("cursor") == ([1], 1)

    # Whatever stops the program from recording stops the caller.
    path = Path(made[0][1].split('"path":"')[1].split('"')[0])
    journal = path / "journal"
    raises(Unrecorded, lambda: Work(main / "one", program=program, timeout=0.0001, attempts=1).apply(PAUSE))
    journal.rename(path / "gone")
    raises(Unavailable, lambda: one.apply(PAUSE), "damaged journal")
    (path / "gone").rename(journal)
    raises(Unavailable, Work(main / "one", program=str(base / "none")).status)

    # A moved repository keeps its journal. A copy must say what it is.
    shutil.copytree(main, base / "copy")
    (base / "copy/two/.git").write_text(f"gitdir: {base}/copy/one/.git/worktrees/two\n")
    main = main.rename(base / "moved")
    (main / "two/.git").write_text(f"gitdir: {main}/one/.git/worktrees/two\n")
    one, two = Work(main / "one", program=program), Work(main / "two", program=program)
    assert one.status()["head"] == two.status()["head"] == head
    copy = Work(base / "copy/two", program=program)
    raises(Unavailable, copy.status, "--separate")
    assert itl(base / "copy/two", "init")[0] == 2
    assert itl(base / "copy/two", "init", "--separate")[0] == 0
    assert copy.status()["events"] == 0 and one.status()["head"] == head

    # A restored backup starts paused, and work claimed before cannot finish in it.
    (base / "backups").mkdir(mode=0o700)
    one.apply(claim("c", 3600), id="k3")
    code, text, _ = itl(main / "one", "backup", str(base / "backups"))
    backup = text.split('"path":"')[1].split('"')[0]
    assert code == 0 and itl(main / "one", "backup", str(base / "backups"))[1] == text.replace('"new":true', '"new":false')
    assert itl(main / "one", "restore", backup)[0] == 2
    one.apply(settle("c", "e", "k3", "done"))
    shutil.rmtree(path)
    raises(Unavailable, one.status, "restore")
    code, text, message = itl(main / "one", "restore", backup)
    assert code == 0, message
    assert one.status()["paused"] and one.show("e")["consumers"][0]["state"] == "leased"
    raises(Refused, lambda: one.apply(claim("c", 1)), "paused")
    one.apply(ACTIVATE)
    raises(Refused, lambda: one.apply(settle("c", "e", "k3", "done")), "paused")
    one.apply(settle("c", "e", "k3", "retry"))
    assert one.one(claim("c", 1))["work"] and itl(main / "one", "audit")[0] == 0
    damaged = Path(backup) / "journal/0000000000000000/events"
    damaged.write_bytes(damaged.read_bytes()[:-1])
    assert itl(main, "verify", backup)[0] == 2


if __name__ == "__main__":
    memory = Path("/dev/shm")
    with tempfile.TemporaryDirectory(dir=memory if memory.is_dir() else None) as folder:
        check(sys.argv[1], Path(folder))
