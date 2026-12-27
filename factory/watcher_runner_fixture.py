"""One bounded, invented watcher exercise per invocation. No live repository or dispatch arguments."""
from __future__ import annotations

import json
import os
from time import monotonic

from factory.base.refs import LINE, key
from factory.landing import commit_writer, writer_workspace as workspace
from factory.services import watcher_checkpoint as checkpoint, watcher_repair
from factory.services.watcher_runner import Runner
from factory.services.watcher_runner_lab import rehearsal


def _rows(s):
    return {r["member"]["team"]:r for r in s["rows"].values()}


def _summary(w, state, ready, seconds):
    rows = state["rows"].values()
    return dict(proposed=ready, outcomes={r["member"]["team"]:r["state"] for r in rows},
                admitted=sum(r["state"] == "accepted" for r in rows),
                questions=len(w.book.outstanding(notices=True)), groupMs=round(seconds*1000),
                memberMs=[r["elapsedMs"] for r in rows if "elapsedMs" in r])


def _drain(w):
    w.update(mode="shadow")
    runner = Runner(w)
    view = runner.run()
    ready = sum(i["disposition"] == "ready" for i in view["items"])
    w.delegate()
    start = monotonic()
    state = runner.run()
    return state, _summary(w, state, ready, monotonic()-start)


def _offer(w, team, title=None, **kw):
    revision = w.commit({"docs/"+team+".md":"# "+(title or team)+"\n"})
    w.offer(team, revision, **kw)
    return revision


def _account(w, revisions):
    receipts = []
    for rev in revisions:
        r = w.writer.receipt("land-candidate/"+rev)
        assert r and w.writer.ancestor(rev, r["after"])
        # Separately generated fixture IDs and clocks differ. Compare stable obligations and bytes.
        receipts.append((r["state"], len(r["parents"]), r["paths"], r["evidence"]["integrity"],
                         [(b["session"],b["sha256"],b["bytes"],b["access"],b["disposition"])
                          for b in r["evidence"]["bindings"]]))
    with w.writer.ledger() as ledger:
        pending = dict(ledger.db.execute("SELECT consumer,count(*) FROM deliveries WHERE state='pending' GROUP BY consumer"))
        assert pending == dict.fromkeys(commit_writer.EFFECTS, len(revisions))
    return receipts, pending


def _checkpoint(pins):
    """The actual Q169 controller in shadow. Synthetic local/public object mapping, no transport."""
    with checkpoint.rehearsal() as (git, operator, resume):
        before = git.refs()
        operator.restrictions("clear")
        operator.hold()
        tip = before[1]
        first = None
        for pin in pins:
            assert pin["authorized"] is False
            tip = git.commit([tip])
            operator.admit(tip, tip, key(pin))
            if not first:
                first = resume().select()
        assert first["line"] != tip and first["mapping"][0]["receipt"] == key(pins[0])
        try:
            resume().enqueue(first)
        except checkpoint.Blocked as exc:
            assert str(exc) == "global no-push decision"
        else:
            raise AssertionError("missed push stop")
        status = resume().handback()
        assert status["shadow"] and git.refs() == before and status["checkpoints"] == 0
        return len(status["waiting"])


def burst():
    teams = ("ash", "birch", "cedar")
    with rehearsal() as w:
        revisions = [_offer(w, team) for team in teams]
        state, summary = _drain(w)
        assert summary["admitted"] == 3 and not summary["questions"]
        pins = Runner(w).checkpoints()
        assert [pin["revision"] for pin in pins] == revisions
        assert [p["before"] for p in pins] == [w.base, pins[0]["line"], pins[1]["line"]]
        assert len(state["first"]) == 3 and Runner(w).run() == state
        known, effects = _account(w, revisions)
        assert _checkpoint(pins) == 3
    with rehearsal() as manual:
        revisions = [_offer(manual, team) for team in teams]
        for rev in revisions:
            manual.manual(rev)
        assert _account(manual, revisions) == (known, effects)
    return dict(summary, equivalentReceipts=len(known), downstream=effects, waitingAtCheckpoint=len(pins))


def blocked():
    with rehearsal() as w:
        a = _offer(w, "ash", kind="managed")
        b = w.commit({"docs/birch.md":"# Birch\n"}, parents=[a])
        w.offer("birch", b, base=a)
        c = _offer(w, "cedar")
        state, summary = _drain(w)
        assert summary["outcomes"] == dict(ash="refused", birch="deferred", cedar="accepted")
        assert w.writer.ref(LINE) == c and not _rows(state)["birch"].get("attempt")
        return summary


def conflict():
    with rehearsal() as w:
        revisions = []
        for team in ("ash", "birch"):
            revisions.append(w.commit({"docs/start.md":"# "+team+"\n"}))
            w.offer(team, revisions[-1])
        _, summary = _drain(w)
        assert summary["outcomes"] == dict(ash="accepted", birch="refused")
        case, = w.book.outstanding()
        assert case["kind"] == "authored"

        def refresh(pin):
            # Synthetic operator confirmation for this single known conflict, never an eligibility grant.
            assert pin["revision"] == revisions[1] and pin["expectedLine"] == revisions[0]
            return dict(pin, effect="none", disposition="blocked", reason="authored", control=key(w.writer.mode()))

        def prepare(row):
            return watcher_repair.prepare(w.book, row["id"], row["token"], w.writer, refresh)

        opened = prepare(case)
        assert opened["disposition"] == "prepared"
        folder = w.root.with_name(w.root.name+"-"+opened["repair"]["workspace"])
        (folder/"docs/start.md").write_text("# Both sources\n")
        workspace.jj(folder, "commit", "-m", "Resolve the invented conflict", snapshot=True)
        committed = prepare(opened)
        w.resolution(case["id"])
        w.delegate()
        state = Runner(w).run()
        row, = [r for r in state["rows"].values() if r["member"]["team"] == "birch" and r["state"] == "accepted"]
        run = row["quick"]
        assert run["parents"] == revisions and all(w.writer.ancestor(r, row["line"]) for r in revisions)
        assert {d["base"] for d in run["ranges"]["sides"] if d["revision"] == row["line"]} == set(revisions)
        assert prepare(committed)["disposition"] == "accepted" and not w.book.outstanding()
        return dict(summary, recovery="reviewed two-parent admission", remaining=0)


def interruption():
    outcomes = {}
    for edge in ("frozen", "planned", "reply"):
        with rehearsal() as w:
            rev = _offer(w, "ash")
            w.delegate()

            def exit_at(stage, _):
                if stage == edge:
                    os._exit(77)

            child = os.fork()
            if not child:
                try:
                    w.fault = exit_at
                    Runner(w).run()
                finally:
                    os._exit(2)
            _, status = os.waitpid(child, 0)
            assert os.waitstatus_to_exitcode(status) == 77
            w.restart()
            assert (w.writer.ref(LINE) == rev) == (edge == "reply")
            state = Runner(w).run()
            row, = state["rows"].values()
            assert row["state"] == "accepted" and w.writer.ref(LINE) == rev
            assert len(state["first"]) == 1 and len(Runner(w).checkpoints()) == 1
            _account(w, [rev])
            outcomes[edge] = row["state"]
    return outcomes


def competing():
    outcomes = {}
    for action in ("manual", "stale", "satisfied", "indirect", "unknown"):
        with rehearsal() as w:
            rev = _offer(w, "ash")
            other = w.commit({"docs/other.md":"# Separate\n"})
            w.delegate()

            def manual(stage, _):
                if stage != "planned":
                    return
                if action == "manual":
                    w.manual(rev)
                elif action == "stale":
                    w.manual(other)
                elif action == "unknown":
                    raise OSError("invented interruption")
                else:
                    w.manual(rev, submission="separate/"+rev)
                    if action == "satisfied":
                        w.manual(rev)

            w.fault = manual
            state = Runner(w).run()
            row, = state["rows"].values()
            assert not Runner(w).checkpoints()
            if action in ("stale", "unknown"):
                assert state["stopped"]
                assert w.writer.ref(LINE) == (other if action == "stale" else w.base)
            outcomes[action] = row["state"]
    assert outcomes == dict(manual="accepted", stale="refused", satisfied="satisfied", indirect="indirect", unknown="uncertain")
    return outcomes


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    demonstrations = {f.__name__:f for f in (burst, blocked, conflict, interruption, competing)}
    parser.add_argument("exercise", choices=demonstrations)
    print(json.dumps(demonstrations[parser.parse_args().exercise](), sort_keys=True))
