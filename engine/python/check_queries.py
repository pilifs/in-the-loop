"""Cross-language contract run by the CLI adoption suite."""
from dataclasses import replace
from hashlib import sha256
import json
import subprocess
import sys

from itl import Arrival, Choice, Claim, History, Node, _check_minimum, _static_order


def refused(action):
    try:
        action()
    except ValueError:
        return
    raise AssertionError("comparison accepted invalid evidence")


def check_order():
    """Results list their nodes in the standard sorter's order. The client's own pass must give that order."""
    from graphlib import CycleError, TopologicalSorter
    from random import Random
    draw = Random(7)
    cycles = 0
    for size in range(1, 13):
        for _ in range(60):
            names = [f"n{i}" for i in range(size)]
            draw.shuffle(names)
            # A graph whose needs are all named after their own entry, or all before it, or anywhere: repeated,
            # outside the keys in two of the three, and with back edges in the last.
            shape = draw.randrange(3)
            graph = {}
            for at, name in enumerate(names):
                pool = (names[:at] + ["x", "y"], names[at + 1:], names + ["x"])[shape]
                graph[name] = tuple(draw.choice(pool) for _ in range(draw.randrange(4) if pool else 0))
            try:
                expected = tuple(TopologicalSorter(graph).static_order())
            except CycleError as exc:
                cycles += 1
                try:
                    _static_order(graph)
                except CycleError as same:
                    assert same.args == exc.args
                else:
                    raise AssertionError("a cycle went unnoticed")
            else:
                assert _static_order(graph) == expected, graph
    assert 20 < cycles < 400
    # A need takes its place where it is first named, ahead of an entry that waits for nothing.
    assert _static_order({"a": ("c",), "b": (), "c": ()}) == ("c", "b", "a")
    assert _static_order({}) == ()


def check(binary):
    pin = sha256(b"data").hexdigest()
    steps = [Node("setup"), Node("bytes", ["setup"], kind="artifact", sha256=pin),
             Node("other", kind="artifact", sha256=pin), Node("checker", ["bytes"]),
             Node("review", ["setup", "instructions"]), Node("instructions"),
             Node("independent"), Node("lost", gap="missing receipt"), Node("also")]
    claims = [Claim("publication", ["checker"], ["review"], "refuted"),
              Claim("measurement", ["checker"]), Claim("mixed", ["checker", "lost"]),
              Claim("missing", [], ["review"]), Claim("peer", ["independent"])]
    h = History(steps, claims, revision="sample", omitted=3, binary=binary)
    restored = History.restore(h.export(), expected=h.pin, binary=binary)
    refused(lambda: History.restore(h.export() + b" ", expected=h.pin))
    # Other bytes for the same inventory, under their own digest: the canonical form alone is restored.
    loose = h.export() + b" "
    try:
        History.restore(loose, expected=sha256(loose).hexdigest())
    except ValueError as exc:
        assert str(exc) == "expected a canonical history", exc
    else:
        raise AssertionError("restored a history that is not canonical")
    refused(lambda: History(steps * 2, claims, revision="sample"))
    refused(lambda: History(steps, [Claim("unbound", ["absent"])], revision="sample"))
    with h, restored:
        before = h.fork(["setup", "instructions", "review"]).verify()
        assert before.first == {"setup", "instructions"}
        assert before.status("mixed") == "reopened" and "lost" in before.incomplete
        assert before.summary()["total"] == 8
        reasons = list(before.explain("publication"))
        assert {(e["role"], e["path"][0]) for e in reasons} == {
            ("evidence", "setup"), ("context", "instructions"), ("context", "setup")}
        assert before.experiments()[0].observation == "setup"
        assert "mixed" in before.experiments()[0].also_blocked
        refusal = lambda: h.fork(["setup"], withhold=["other"], replace={"bytes": "other"})
        refused(refusal)
        refused(lambda: h.fork(["setup"], replace={"checker": "other"}))
        match = h.fork(["setup"], replace={"bytes": "other"}).verify()
        assert match.transferred == (("bytes", "other"),)
        assert match.status("measurement") == "supported"
        assert {n.id for n in match.support("measurement")} == {"other", "bytes", "checker"}
        assert {n.id for n in match.support("publication")} >= {"other", "setup", "review"}
        assert match.status("publication") == "reopened"
        assert match.status("mixed") == "unknown"
        assert match.summary()["context_only"] == 1
        assert h.fork().status("missing") == "unknown"
        assert restored.check(match.receipt()).receipt() == match.receipt()
        assert restored.check(match.receipt(), expected=match.question).transferred == match.transferred
        refused(lambda: restored.check(h.fork().receipt(), expected=match.question))
        refused(lambda: restored.check(h.fork(["setup"]).receipt(), expected=match.question))
        refused(lambda: restored.check(match.receipt().replace(b"supported", b"unknown")))
        refused(lambda: replace(match, incomplete=frozenset()).verify())
        plan = h.plan(["setup", "also", "independent"], preserve=["publication"],
                      group_by=lambda n: "shared" if n.id in ("setup", "also") else n.id)
        assert plan.conflicts["shared"] == ("also", "setup")
        assert plan.candidate.verify().changed == ("independent",)
        assert plan.candidate.status("publication") == "supported" and not plan.unresolved
        constrained = h.plan(["also"], preserve=["mixed"], eligible=["also", "independent"],
                             group_by=lambda n: "same")
        assert constrained.conflicts["same"] == ("also", "independent")
        assert constrained.unresolved == ("mixed",)
        assert before.receipt() == h.fork(reversed(before.changed)).receipt()


def check_partition(binary):
    from itl import _encode, _exposure
    steps = [Node("a1"), Node("b1", ["a1"]), Node("a2", ["b1", "report"]),
             Node("report", ["a1"]), Node("b2", ["a2"]), Node("joint", ["a2", "b2"])]
    claims = [Claim("a", ["report"], ["a2"]), Claim("b", ["b2"]), Claim("both", ["joint"]),
              Claim("unknown", [], ["b2"])]
    with History(steps, claims, revision="shared", omitted=9, binary=binary) as h:
        turns = ["a1", "b1", "a2", "b2"]
        def split(**kw):
            return h.partition(turns, group_by=lambda n: n.id[0], **kw)

        study = split()
        assert study.boundaries == {"b1": ("a1", None), "a2": ("b1", "a1"), "b2": ("a2", "b1")}
        assert study.exposed("b1", original=True) == set(h.claims)
        assert study.exposed("b1") == {"b", "both", "unknown"}
        assert study.edits_for("a") == ("a1", "a2")
        assert study.migration.status("a") == "reopened"
        assert study.migration.reusable("a") == ("report",)
        assert study.path("a", "b1", original=True) == ("b1", "a2")
        assert study.path("a", "b1") == ()
        assert study.path("b", "b1") == ("b1", "b2")
        assert split(keep=["a2"]).path("a", "b1") == ("b1", "a2")
        assert split(withhold=["b1"]).incomplete == set(h.claims)
        assert study.incomplete == {"unknown"} and study.summary()["migration"]["omitted"] == 9
        assert not h.partition(turns, group_by=lambda n: "one").migration.affected
        assert h.check(study.receipt(), expected=study.question).summary() == study.summary()
        refused(lambda: h.check(split(keep=["a2"]).receipt(), expected=study.question))
        refused(lambda: h.check(_encode(dict(json.loads(study.receipt()), after="0"*64))))
        refused(lambda: _exposure(h, study.edits, study.inputs, [0] * len(h.claims)))
        refused(lambda: h.partition(["a1", "a2"], group_by=lambda n: n.id))
        refused(lambda: split(keep=["a1"]))
        refused(lambda: split(edits={"bad": ["none"]}))
        changes = {str(i): ["b1", "report"] if i % 2 else ["a2"] for i in range(1027)}
        wide = split(edits=changes)
        assert wide.exposed("1026") == {"a", "both"}
        assert wide.exposed("1025") == set(h.claims)
        assert wide.summary()["pairs_after"] == 514 * 2 + 513 * 4


def check_equal_cost(binary):
    from pathlib import Path
    from itl import BlockedStart, _encode

    def cli(*args):
        return subprocess.check_output([binary, *args], text=True).strip()

    def run(*args):
        key = cli("id")
        cli("run", "--once", key, *args, "--", "true")
        return key

    edit = run()
    a = run("--context-from", edit)
    c = run("--context-from", edit)
    d = run("--uses", a)
    b = run("--context-from", c, "--uses", d)
    parent = cli("impact", "--head")
    args = ["impact", edit, "--protect", b]
    answer = json.loads(cli(*args, "--json"))["protection"]["isolation"]
    assert answer["minimum"] == [a, c] and answer["exposed"] == [edit]
    assert answer["blocked"] == dict(starts=[a, b], turn=b, input=d)
    report = cli(*args)
    assert f"{b} retains input {d}" in report and "same cost" in report
    path = Path("equal-cost.json")
    native = json.loads(cli(*args, "--prepare", path, "--json"))
    assert [s["turn"] for s in native["starts"]] == [a, c]
    with History.local(binary=binary, at=parent) as h:
        plan = h.isolate([edit], preserve=[b])
        assert plan.starts == (a, c) and plan.cost == 2 and plan.exposed == {edit}
        assert plan.blocked == BlockedStart((a, b), b, d)
        assert h.check(plan.receipt(), expected=plan.question).blocked == plan.blocked
        request = h.request(path.read_bytes(), expected=native["request"])
        assert plan.prepare(request.attempts).pin == request.pin
        assert request.plan.receipt() == plan.receipt()

        # Without a tie, A+B is the only minimum. Neither client may
        # launch B on the stale D or silently charge for the dearer C.
        blocked = h.isolate([edit], preserve=[b], costs={a: 1, b: 1, c: 2})
        assert blocked.starts == (a, b) and blocked.cost == 2
        assert blocked.blocked == plan.blocked
        refused(lambda: blocked.prepare())
        forged = json.loads(request.receipt())
        forged["costs"] = blocked.costs
        forged["attempts"] = sorted([(a, request.attempts[a]), (b, request.attempts[c])])
        raw = _encode(forged)
        denial = subprocess.run([binary, "impact", "--request-stdin", sha256(raw).hexdigest(), "--status"],
                                input=raw, capture_output=True)
        assert denial.returncode == 2 and f"required input {d} still depends on a change".encode() in denial.stderr
    assert cli("impact", "--head") == parent


def check_isolation(binary):
    from itl import Continuation, _encode
    turns = [Node("edit"), Node("common", ["edit"]), Node("left", ["common"]),
             Node("right", ["common"]), Node("join", ["left", "right"]),
             Node("review", ["common"]), Node("lost", gap="missing report")]
    roles = [Continuation(n.id, n.needs[0], also_used=n.id == "review")
             for n in turns if len(n.needs) == 1]
    claims = [Claim("publication", ["join"]), Claim("manual", ["review"]),
              Claim("gap", ["lost"], ["right"]), Claim("unbound", [])]
    with History(turns, claims, continuations=roles, revision="shared", binary=binary) as h:
        def protect(**options):
            return h.isolate(["edit"], preserve=["publication"], **options)
        basic = protect()
        assert basic.starts == ("common",) and basic.cost == 1
        assert not basic.exposed and basic.incomplete == {"unbound", "gap"}
        assert basic.migration.status("manual") == "reopened"
        prices = {"common": 3, "left": 1, "right": 1}
        split = protect(costs=prices, withhold=["edit"])
        assert split.starts == ("left", "right") and split.cost == 2
        assert split.exposed == {"manual"} and split.incomplete == set(h.claims)
        assert split.migration.status("manual") == "unknown"
        assert h.check(split.receipt(), expected=split.question).cost == 2
        refused(lambda: h.check(basic.receipt(), expected=split.question))
        refused(lambda: h.check(_encode(dict(json.loads(split.receipt()), cost=1))))
        refused(lambda: protect(costs={"review": 1}))
        refused(lambda: protect(costs={"common": True}))
        refused(lambda: protect(costs={"common": 2**32}))
        empty = h.isolate(["review"], preserve=["publication"])
        assert empty.cost == 0 and empty.starts == () and not empty.migration.affected
        blocked = h.isolate(["common"], preserve=["manual"])
        assert blocked.bypass == ("common", "review") and blocked.migration is None
        assert blocked.cost is None and blocked.exposed == {"manual"}
        assert h.check(blocked.receipt()).bypass == blocked.bypass
        assert protect(costs={}).cost is None
        # Splitting a false certificate across repeated arcs must still
        # respect the price of the one common edge.
        refused(lambda: _check_minimum(basic.original, {"common": 1, "left": 2}, {"join"},
                                      ("left",), 2, [("edit", "common", 1)] * 2
                                      + [("common", "left", 2), ("left", "join", 2)],
                                      edges={"common": "edit", "left": "common"}))


    # The winner and selected bytes were present when the prior
    # turn ran. The other candidate's later file was never read.
    pin = sha256(b"same").hexdigest()
    nodes = [Node("winner"), Node("late"), Node("done", ["late"], kind="completion"),
             Node("bytes/winner", ["winner"], kind="artifact", sha256=pin),
             Node("bytes/late", ["late", "done"], kind="artifact", sha256=pin),
             Node("prior", ["bytes/pick"]), Node("new", ["prior"])]
    with History(nodes, [Claim("review", ["new"])], revision="pending", binary=binary,
                 continuations=[Continuation("new", "prior")],
                 choices=[Choice("pick", [("winner", 1), ("late", "pending")], pass_bytes=True)],
                 arrivals=[Arrival("pick", "late", "done", 3, True)]) as h:
        plan = h.isolate(["prior"], preserve=["review"])
        assert plan.handoffs("new") == ("pick", "winner")
        refused(lambda: plan.with_inputs({"new": ["late"]}))
        hidden = h.isolate(["prior"], preserve=["review"], withhold=["bytes/pick"])
        assert hidden.handoffs("new") == ("winner",)


def check_supplies(binary):
    """A guarded batch can select two ways to rebuild the same file."""
    from itl import Supply, _encode
    from pathlib import Path

    def out(*args):
        return subprocess.check_output([binary, *args], text=True, stderr=subprocess.PIPE).strip()

    def record(*args):
        key = out("id")
        out("run", "--once", key, *args, "--", "true")
        return key

    def blocked(cmd):
        before = out("impact", "--head")
        assert subprocess.run(cmd, capture_output=True).returncode == 2
        assert not Path("launched").exists() and out("impact", "--head") == before

    # One producer was still running when a pick observed it. A dependency
    # on the eventual exit is different from a dependency on the start.
    a = record("--output", "tracked")
    b = out("id")
    with subprocess.Popen([binary, "run", "--once", b, "--output", "tracked",
                           "--", "sh", "-c", "echo ready; read x"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True) as child:
        assert child.stdout.readline().strip() == "ready"
        pick = out("pick", a, b)
        child.communicate("done\n")
        assert child.returncode == 0
    report = record("--uses", a, "--uses", b, "--output", "tracked")
    check = record("--input", report, "tracked")
    human = record("--uses", report)
    parent = out("impact", "--head")
    file = "bytes/" + report
    methods = {"from α": Supply(file, 2, ["bytes/" + a]), "exit": Supply(file, 1, ["receipt/" + b])}
    with History.local(at=parent, binary=binary) as h:
        forecasts = {"left": h.fork([a]), "right": h.fork([b]), "either": h.fork([report])}
        def plan(offers):
            return h.allocate(forecasts, preserve=[human, check], budget=3, offers=offers)
        p = plan(methods)
        assert p.gain == 3 and p.selected == ("exit", "from α")
        refused(lambda: plan({"bad": Supply(file, 1, [b])}).prepare())
        refused(lambda: p.prepare(dict.fromkeys(p.selected, out("id"))))
        refused(lambda: p.prepare(instructions={"exit": "abc"}))
        refused(lambda: p.prepare(instructions={"other": "a"*64}))
        session = json.loads(out("impact", "--export"))["workflow"]["steps"][0]["session"]
        refused(lambda: p.prepare({"exit": out("id"), "from α": session}))
        assert plan({"pick": Supply(file, 1, [pick, "bytes/" + pick])}).prepare().progress().outstanding == ("pick",)
        pins = {"from α": sha256(Path("untracked").read_bytes()).hexdigest()}
        req = p.prepare(instructions=pins)
        target = Path("supply request")
        raw = req.receipt()
        target.write_bytes(raw)
        assert b"untracked" not in raw and b"exit" not in raw
        pin = req.pin
        assert p.request(raw, expected=pin).receipt() == raw
        refused(lambda: p.request(raw, expected="0"*64))
        for field, value in (("uses", [a]), ("attempt", b), ("output", a), ("program", "true")):
            data = json.loads(raw)
            data["attempts"][0][field] = value
            altered = _encode(data)
            refused(lambda: p.request(altered, expected=sha256(altered).hexdigest()))
        before = req.progress(target, at=parent)
        assert before.outstanding == p.selected and before.review is None and not before.unconfirmed
        assert out("impact", "--head") == parent
        touch = ["touch", "launched"]
        def first(argv, result="one"):
            return req.command("from α", argv, request=target, output=result,
                               files={a: "tracked"}, instructions="untracked")
        cmd = first(touch)
        refused(lambda: req.command("from α", touch, request=target, output="one", instructions="untracked"))
        refused(lambda: req.command("exit", touch, request=target, output="one", instructions="untracked"))
        i = cmd.index("--input")
        blocked(cmd[:i] + ["--uses", a] + cmd[i+3:])
        blocked(cmd[:i] + ["--input", b] + cmd[i+2:])
        blocked(cmd[:i] + cmd[i:i+3] + cmd[i:])
        blocked([x if x != "tracked" else "untracked" for x in cmd])
        blocked([x if x != "untracked" else "tracked" for x in cmd])
        blocked(first(touch, "tracked"))
        blocked([binary, "impact", "--request", target, pin, "--budget", "1"])
        blocked([binary, "impact", "--request", target, pin])
        second = req.command("exit", touch, request=target, output="two")
        blocked(["--context-from" if x == "--uses" else x for x in second])
        # An unfinished attempt does not block an unrelated launch. Replaying
        # the intermediate head must never borrow the later completion.
        with subprocess.Popen(first(["sh", "-c", "echo ready; read x; cp tracked one"]), text=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as pending:
            assert pending.stdout.readline().strip() == "ready"
            wait = req.progress()
            assert wait.unconfirmed == ("from α",) and wait.review.gain == 0
            blocked(cmd)
            subprocess.run(req.command("exit", ["cp", "tracked", "two"], request=target, output="two"), check=True)
            partial = req.progress()
            assert not partial.outstanding and partial.unconfirmed == ("from α",) and partial.review.gain == 2
            pending.communicate("done\n")
            assert pending.returncode == 0
        end = out("impact", "--head")
        complete = req.progress(at=end)
        assert all(v == "complete" for v in complete.states.values()) and complete.review.gain == 3
        assert complete.review.summary()["reopened"] == 3
        assert len(complete.review.transfers) == 2
        both = complete.review.reuse([a, b])
        assert both.impact.status(check) == "reopened"
        assert {why for _, _, why in both.reasons()} == {"changed source"}
        one = complete.review.reuse([a], withhold=[b])
        assert one.impact.status(check) == "reopened" and check in one.impact.incomplete_claims
        branch = complete.review.trial.branch
        packet = branch.pack(both.receipt())
        _, checked = History.replay(packet, directory=out("path"), expected=both.question, binary=binary)
        assert checked.receipt() == both.receipt()
        assert req.check_progress(partial.receipt(), at=partial.revision).review.gain == 2
        refused(lambda: req.check_progress(partial.receipt(), at=end))
        refused(lambda: req.check_progress(complete.receipt()+b" ", at=end))
        blocked(first(touch, "another"))
        assert req.status(target, at=end) == req.status()
        # A different question at the same IDs cannot use those reservations.
        rival = p.prepare(req.attempts)
        assert rival.pin != pin and {s["state"] for s in rival.status()["starts"]} == {"conflict"}
        refused(lambda: rival.progress())
        # Failed launches and unobserved outputs remain spent.
        loss = p.prepare()
        target.write_bytes(loss.receipt())
        subprocess.run(loss.command("exit", ["true"], request=target, output="absent"), check=True)
        cmd = loss.command("from α", ["false"], request=target, output="absent", files={a: "tracked"})
        assert subprocess.run(cmd).returncode == 1
        lost = loss.progress()
        assert lost.states == {"exit": "incomplete", "from α": "failed"}
        assert not lost.review.gain and not lost.outstanding
        # An independent offer without any declared inputs can start from
        # the narrower trial, preserving the original claim inventory.
        extra = lost.review.allocate(1, costs={file: 1}).prepare()
        target.write_bytes(extra.receipt())
        subprocess.run(extra.command(file, ["cp", "untracked", "extra"], request=target, output="extra"), check=True)
        different = extra.progress()
        assert different.states[file] == "complete" and not different.review.gain
        assert different.review.results["left"].statuses[file] == "different"
        assert different.review.trial.branch.claims == h.claims
        archived = out("path")
    with History.local(archived, at=parent, binary=binary) as h:
        reopened = h.check(p.receipt(), expected=p.question).request(raw, expected=pin)
        for step in (before, wait, partial, complete):
            reopened.check_progress(step.receipt(), at=step.revision)

        from itl import SupplyProgress

        def check_packet(step):
            packet = step.export()
            args = dict(expected=step.request.pin, at=step.revision, directory=archived, binary=binary)
            other = SupplyProgress.replay(packet, **args)
            assert other.receipt() == step.receipt() and other.export() == packet
            if other.review:
                assert other.review.receipt() == step.review.receipt()
            return packet, args
        for step in (before, wait, partial, complete, lost):
            check_packet(step)
        packet, args = check_packet(different)
        assert str(archived).encode() not in packet and str(binary).encode() not in packet
        refused(lambda: SupplyProgress.replay(packet, **dict(args, expected=pin)))
        refused(lambda: SupplyProgress.replay(packet, **dict(args, at=parent)))
        for name in ("result", "trials", "request", "progress"):
            data = json.loads(packet)
            if name == "result":
                data["allocation"]["result"]["budget"] += 1
            elif name == "trials":
                data["allocation"]["trials"].clear()
            elif name == "request":
                data[name]["attempts"][0]["attempt"] = report
            else:
                data[name]["review"] = "0"*64
            refused(lambda: SupplyProgress.replay(_encode(data), **args))

        # Reply with a fork on just these observations. Opening the full
        # journal at the same head would include unrelated starts.
        branch = different.review.trial.branch
        with branch:
            change = branch.fork([report], withhold=[a])
            reply = branch.pack(change.receipt())
            refused(lambda: branch.pack(p.receipt()))
        assert len(json.loads(reply)["trials"]) == 2
        def receive(raw):
            return History.replay(raw, directory=archived, expected=change.question, binary=binary)
        rebuilt, actual = receive(reply)
        assert actual.receipt() == change.receipt() and rebuilt.export() == branch.export()
        # A branch is what its projection and its own claims build. A trial on a branch relies on that:
        # it compares journal heads, and builds no second inventory to compare pins.
        assert History._workflow(branch._projection, binary, subjects=branch.claims).pin == branch.pin
        assert rebuilt.pin != History.local(archived, at=branch.revision, binary=binary).pin
        assert rebuilt.pack(actual.receipt()) == reply
        refused(lambda: receive(reply+b" "))
        refused(lambda: History.replay(reply, directory=archived, expected=p.question, binary=binary))
        for field, value in [("inventory", "0"*64), ("roots", []), ("roots", ["--offline"]), ("parent", branch.revision)]:
            data = json.loads(reply)
            data["trials"][0][field] = value
            refused(lambda: receive(_encode(data)))
        refused(lambda: History.restore(h.export(), expected=h.pin, binary=binary).pack(p.receipt()))
        for r in (p, h.fork([a]), h.reselect("listed")):
            data = h.pack(r.receipt())
            assert not json.loads(data)["trials"]
            same, checked = History.replay(data, directory=archived, expected=r.question, binary=binary)
            assert same.pin == h.pin and checked.receipt() == r.receipt()


def check_recovery(binary):
    """The old failure stays verifiable after a separate, explicitly authorized experiment."""
    from pathlib import Path
    from itl import _encode

    def out(*args):
        return subprocess.check_output([binary, *args], text=True, stderr=subprocess.PIPE).strip()

    def head():
        return out("impact", "--head")

    def record(*args):
        key = out("id")
        out("run", "--once", key, *args, "--", "true")
        return key

    def reject(argv):
        before = head()
        r = subprocess.run(argv, capture_output=True)
        assert r.returncode == 2 and head() == before, r
        return r.stderr

    edit = record()
    summary = record("--context-from", edit, "--output", "tracked")
    compare = record("--context-from", edit, "--input", summary, "tracked", "--output", "tracked")
    audit = record("--context-from", edit, "--input", compare, "tracked", "--output", "tracked")
    goal = record("--input", audit, "tracked")
    base = head()
    path, later = Path("original"), Path("successor")
    with History.local(at=base, binary=binary) as h:
        original = h.isolate([edit], preserve=[goal]).prepare()
        path.write_bytes(original.receipt())
        original_cli = [binary, "impact", "--request", path, original.pin]
        prepare = [*original_cli, "--successor", later, "--json"]
        first = original.command(summary, ["sh", "-c", "echo summary >> calls; cp tracked sum"],
                                 request=path, output="sum")
        subprocess.run(first, check=True)
        assert original.progress().successful == (summary,)
        failure = original.command(compare, ["sh", "-c", "echo compare >> calls; echo ready; read x; exit 17"],
                                   request=path, files={summary: "sum"}, output="absent")
        with subprocess.Popen(failure, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as pending:
            assert pending.stdout.readline().strip() == "ready"
            middle = head()
            uncertain = original.progress(at=middle)
            assert uncertain.unconfirmed == (compare,) and not uncertain.blocked
            assert uncertain.outstanding == (audit,) and uncertain.successful == (summary,)
            refused(lambda: original.successor(at=middle))
            reject(prepare)
            assert not later.exists()
            pending.communicate("finish\n")
            assert pending.returncode == 17

        checkpoint = head()
        failed = original.progress(at=checkpoint)
        cause = original.attempts[compare]
        assert failed.blocked == {audit: (cause,)} and not failed.outstanding and not failed.unconfirmed
        assert failed.starts[compare].outcome == '{"Exit":17}' and failed.successful == (summary,)
        assert not original.plan_next(50).selected
        assert f"blocked by failed prerequisite  {cause}" in out(*original_cli[1:], "--status")
        old_audit = original.command(audit, ["sh", "-c", "echo audit >> calls"], request=path,
                                     files={compare: "tracked"}, output="old-audit")
        assert cause.encode() in reject(old_audit)
        reject(failure)
        info = json.loads(subprocess.check_output(prepare))
        successor = original.successor(at=checkpoint)
        assert info["request"] == successor.pin and info["predecessor"] == original.pin
        assert successor.receipt() == later.read_bytes()
        # Preparing the same successor twice cannot create two launch slots.
        assert original.successor(at=checkpoint).receipt() == successor.receipt()
        assert h.request(later.read_bytes(), expected=successor.pin).receipt() == later.read_bytes()
        assert successor.attempts[summary] == original.attempts[summary]
        for k in (compare, audit):
            assert successor.attempts[k] not in original.attempts.values()
        assert successor.plan_next(2).ready == (compare,)
        refused(lambda: successor.command(summary, ["true"], request=later, output="other"))
        reject([later if v == path else successor.pin if v == original.pin else v for v in first])
        forged = json.loads(successor.receipt())
        forged["attempts"] = sorted(original.attempts.items())
        raw = _encode(forged)
        bad = sha256(raw).hexdigest()
        refused(lambda: h.request(raw, expected=bad))
        Path("forged").write_bytes(raw)
        reject([binary, "impact", "--request", "forged", bad, "--status"])
        reject([binary, "impact", "--request", later, successor.pin, "--status", "--at", middle])
        assert head() == checkpoint

        retry = successor.command(compare, ["sh", "-c", "echo compare >> calls; cp sum result"],
                                  request=later, files={summary: "sum"}, output="result")
        finish = successor.command(audit, ["sh", "-c", "echo audit >> calls; cp result proof"],
                                   request=later, files={compare: "result"}, output="proof")
        reject(finish)
        Path("sum").write_text("corrupt")
        reject(retry)
        Path("sum").write_bytes(Path("tracked").read_bytes())
        subprocess.run(retry, check=True)
        reject(retry)
        subprocess.run(finish, check=True)
        reject(finish)
        end = head()
        checked = successor.progress(at=end)
        assert checked.successful == (summary, compare, audit) and goal in checked.restored
        result = successor.observe(at=end)
        assert result.starts[summary].request == original.pin and result.starts[audit].request == successor.pin
        assert successor.check(result.receipt(), at=end).restored == result.restored
        assert goal in json.loads(out("impact", "--request", later, successor.pin, "--json"))["trial"]["restored"]
        assert original.progress(at=end).blocked == failed.blocked
        assert original.receipt() == path.read_bytes()
        assert original.check_progress(failed.receipt(), at=checkpoint).starts[compare].outcome == '{"Exit":17}'
        assert original.progress(at=middle).unconfirmed == (compare,)
        assert Path("calls").read_text().splitlines() == ["summary", "compare", "compare", "audit"]


def check_request(binary):
    from pathlib import Path
    from itl import _encode

    def out(*args):
        return subprocess.check_output([binary, *args], text=True, stderr=subprocess.PIPE).strip()

    def head():
        return out("impact", "--head")

    def blocked(args):
        before = head()
        process = subprocess.run(args, capture_output=True)
        assert process.returncode == 2 and not process.stdout and head() == before, process
        assert not Path("launched").exists()
        return process.stderr

    def start(*args):
        k = out("id")
        out("run", "--once", k, *args, "--", "true")
        return k

    data = start("--output", "tracked")
    edit = start("--input", data, "tracked")
    a = start("--context-from", edit, "--uses", data, "--uses", data,
              "--instructions", "untracked", "--output", "tracked")
    b = start("--context-from", edit, "--input", a, "tracked", "--output", "tracked")
    early = start("--input", a, "tracked")
    check = start("--input", b, "tracked")
    gap = start("--input", b, "absent", "--uses", b)
    context = start("--context-from", edit, "--uses", a, "--output", "tracked")
    context_check = start("--input", context, "tracked")
    parent = head()
    path = Path("my request")
    base = [binary, "impact", edit, "--protect", check, "--protect", early, "--prepare", path, "--handoff", a, data, "--json"]
    info = json.loads(subprocess.check_output(base))
    blocked(base)  # Never overwrite a file, even with the same proposal.
    assert info["parent"] == parent == head() and path.stat().st_mode & 0o077 == 0
    pin = info["request"]
    x, y = [s["attempt"] for s in info["starts"]]
    pairs = {a: x, b: y}
    raw = path.read_bytes()
    assert b"tracked" not in raw and b"launched" not in raw
    with History.local(binary=binary, at=parent) as h:
        request = h.request(raw, expected=pin)
        plan = h.isolate([edit], preserve=[early, check]).with_inputs({a: [data]})
        initial, downstream = request.status(path, at=parent)["starts"]
        unopened = request.progress(path, at=parent)
        assert unopened.outstanding == (a, b) and not unopened.starts and not unopened.restored
        assert unopened.before.status(check) == unopened.after.status(check) == "reopened"
        assert initial["state"] == downstream["state"] == "unrecorded"
        assert initial["instructions"] and not downstream["instructions"]
        assert initial["inputs"] == [data] and initial["uses"] == [data, data]
        assert not initial["waiting_for"] and downstream["waiting_for"] == [x]
        assert plan.prepare(pairs).pin == pin and request.attempts == pairs
        assert request.plan.receipt() == plan.receipt()
        refused(lambda: plan.prepare({a: x, b: x}))
        refused(lambda: plan.prepare({a: x, b: data}))
        occupied = json.loads(out("impact", "--export"))["workflow"]["steps"][0]["session"]
        refused(lambda: plan.prepare({a: x, b: occupied}))
        assert request.status() == request.status(path) and head() == parent
        assert request.progress().receipt() == unopened.receipt()
        assert request.plan_next(0).selected == ()
        first = request.plan_next(1)
        assert first.ready == first.selected == (a,) and first.potential == (early,)
        assert first.needs[check].matches == (b,) and set(first.needs[check].starts) == {a, b}
        all_steps = request.plan_next(2)
        assert all_steps.selected == (a, b) and all_steps.ready == (a,)
        assert all_steps.curve == ((0, 0), (1, 1), (2, 2))
        choice = all_steps.choose(check)
        assert choice.matches == (b,) and choice.ready == (a,) and choice.cost == 2
        assert choice.potential == (check,) and choice.extra == (early,)
        assert all_steps.check_choice(choice.receipt()) == choice
        refused(lambda: all_steps.choose(check, check))
        refused(lambda: all_steps.choose(data))
        refused(lambda: first.choose(check))
        refused(lambda: first.check_choice(choice.receipt()))
        sheet = Path("review.html")
        labels = Path("names.json")
        labels.write_bytes(_encode({a: "Draft", b: "Draft", check: "Cost </script> ✓"}))
        args = ["impact", "--request", path, pin, "--budget", "2", "--at", parent]
        out(*args, "--html", sheet, "--labels", labels)
        assert sheet.stat().st_mode & 0o077 == 0 and head() == parent
        html = sheet.read_text()
        assert "Cost </script>" not in html and "untracked" not in html and data not in html and gap not in html
        facts = json.loads(html.split('id="facts">', 1)[1].split("</script>", 1)[0])
        assert facts["labels"][check] == "Cost </script> ✓" and facts["budget"] == "2"
        assert facts["needs"][check]["matches"] == [b] and facts["best"] == sorted([early, check])
        blocked([binary, *args, "--html", sheet])
        labels.write_bytes(_encode({data: "Private handoff"}))
        blocked([binary, *args, "--html", "hidden.html", "--labels", labels])
        assert not Path("hidden.html").exists()
        reply = Path("selected.json")
        reply.write_bytes(choice.receipt())
        verified = json.loads(out(*args, "--choice", reply, "--json"))
        assert _encode(verified["choice"]) == choice.receipt()
        for wrong in [dict(cost="1"), dict(revision="0" * 64), dict(ready=[b]), dict(command=[]),
                      dict(matches=[a, b]), dict(extra=[]), dict(goals=[check, check])]:
            forged = _encode(dict(json.loads(choice.receipt()), **wrong))
            refused(lambda: all_steps.check_choice(forged))
            reply.write_bytes(forged)
            blocked([binary, *args, "--choice", reply])
        assert request.check_next(first.receipt(), budget=1, at=parent).receipt() == first.receipt()
        refused(lambda: request.check_next(first.receipt(), budget=2, at=parent))
        refused(lambda: request.check_next(first.receipt() + b" ", budget=1, at=parent))
        for bad in (None, False, -1, 1.5, 2**64):
            refused(lambda: request.plan_next(bad))
        blocked([binary, "impact", edit, "--budget", "2"])
        assert "consider next" in out("impact", "--request", path, pin, "--budget", "1")
        for bad in (raw + b"\n", b" " * (1024 * 1024 + 1)):
            status = subprocess.run([binary, "impact", "--request-stdin", pin, "--status"],
                                    input=bad, capture_output=True)
            assert status.returncode == 2 and not status.stdout and head() == parent
        refused(lambda: h.isolate([edit], preserve=[gap]).prepare())
        refused(lambda: h.isolate([edit], preserve=[early, check], withhold=[data]).prepare())
        refused(lambda: h.request(raw + b" ", expected=pin))
        alternative = h.isolate([edit], preserve=[early, check], costs={a: 4, b: 2}).with_inputs({a: [data]}).prepare(pairs)
        foreign = Path("different prices")
        foreign.write_bytes(alternative.receipt())
        assert alternative.pin != pin
        modest = alternative.plan_next(3)
        assert modest.selected == () and modest.minimum_for_gain == 4
        assert alternative.plan_next(2**64 - 1).curve == ((0, 0), (4, 1), (6, 2))
        child = ["sh", "-c", "touch launched"]
        def command(**kwargs):
            return request.command(a, child, request=path, files={data: "tracked"}, **kwargs)
        full = command(output="new", instructions="untracked")
        assert full.count("--uses") == 2
        refused(lambda: request.command(a, child, request=path, output="new"))
        refused(lambda: request.command(b, "true", request=path, files={a: "new"}, output="other"))
        blocked(command(output="new"))
        blocked(command(output="new", instructions="tracked"))
        blocked(command(output="tracked", instructions="untracked"))
        Path("dangling").symlink_to("missing")
        blocked(command(output="dangling", instructions="untracked"))
        blocked([*full[:-4], "--context-from", edit, *full[-4:]])
        blocked([*full[:-4], "--session", a, *full[-4:]])
        for k in ("--once", "--uses", "--input", "--output"):
            i = full.index(k)
            blocked(full[:i] + full[i + (3 if k == "--input" else 2):])
        blocked([v if v != pin else "0" * 64 for v in full])
        blocked([v if v != "tracked" else "untracked" for v in full])
        for corrupt in [dict(inputs=[[a, edit]]), dict(attempts=[[a, x]]), dict(costs=[]),
                        dict(parent="0" * 64), dict(preserve=[data]), dict(program=["true"])]:
            invalid = _encode(dict(json.loads(raw), **corrupt))
            bad = sha256(invalid).hexdigest()
            refused(lambda: h.request(invalid, expected=bad))
            path.write_bytes(invalid)
            blocked([bad if v == pin else v for v in full])
        path.write_bytes(raw)
        def second(spec, file, argv):
            return spec.command(b, argv, request=file, files={a: "new"}, output="other")
        blocked(second(request, path, child))
        launch = request.command(a, ["cp", "tracked", "new"], request=path, instructions="untracked",
                                 files={data: "tracked"}, output="new")
        subprocess.run(launch, check=True)
        recorded, last = request.status(path)["starts"]
        partial = request.progress(path)
        assert partial.outstanding == (b,) and partial.starts[a].output == "same"
        more = partial.after.plan_matches(preserve=plan.preserve, costs={"bytes/" + b: 2})
        assert more.cost == 2 and more.potential == (check,)
        assert partial.after.history._worker is None
        rest = request.plan_next(1)
        refused(lambda: rest.choose(early))
        refused(lambda: rest.check_choice(first.choose(early).receipt()))
        assert rest.ready == rest.selected == (b,) and rest.potential == (check,)
        assert not rest.needs[early].starts and rest.needs[check].starts == (b,)
        refused(lambda: request.check_next(first.receipt(), budget=1, at=partial.revision))
        refused(lambda: alternative.plan_next(1))
        assert partial.after.status(check) == "reopened" and partial.restored == (early,)
        assert request.check_progress(partial.receipt(), path, at=partial.revision).outstanding == (b,)
        assert request.check_progress(partial.receipt(), at=partial.revision).outstanding == (b,)
        refused(lambda: alternative.progress(foreign))
        assert recorded["state"] == "recorded" and recorded["outcome"] == {"Exit": 0}
        assert last["state"] == "unrecorded" and not last["waiting_for"]
        assert alternative.status(foreign)["starts"][0]["state"] == "conflict"
        assert "--status" in blocked([binary, "impact", "--request", path, pin]).decode()
        blocked(full)
        start()  # an unrelated event is allowed
        blocked(second(alternative, foreign, child))
        wrong = second(request, path, child)
        assert x in wrong
        blocked([a if v == x else "tracked" if v == "new" else v for v in wrong])
        subprocess.run(second(request, path, ["cp", "new", "other"]), check=True)
        end = head()
        result = request.observe(at=end)
        progress = request.progress(path, at=end)
        assert progress.restored == result.restored and progress.after.receipt() == result.after.receipt()
        assert not progress.outstanding and not progress.unconfirmed
        assert request.plan_next(1).curve == ((0, 0),)
        assert request.check_next(first.receipt(), budget=1, at=parent).ready == (a,)
        refused(lambda: request.check(progress.receipt(), at=end))
        refused(lambda: request.check_progress(partial.receipt(), path, at=end))
        assert request.progress(path, at=partial.revision).receipt() == partial.receipt()
        assert result.restored == (early, check) and result.trial.excluded_starts == 1
        assert all(s.request == pin and s.declarations == "match" for s in result.starts.values())
        assert json.loads(result.receipt())["schema"] == "itl-fresh-review/v3"
        assert request.check(result.receipt(), at=end).receipt() == result.receipt()
        refused(lambda: alternative.observe(at=end))
        refused(lambda: request.check(result.receipt() + b" ", at=end))
        blocked([binary, "impact", "--request", foreign, alternative.pin])
        cli = json.loads(out("impact", "--request", path, pin, "--json", "--at", end))
        assert cli["trial"]["restored"] == [early, check] and cli["incomplete"] == [gap]
        assert [row["request"] for row in cli["trial"]["fresh"]] == [pin, pin]
        assert History.local(binary=binary, at=end).revision == end
        assert h.trial([x, y], at=end).branch.pin == result.trial.branch.pin
        # Unmarked attempts, even exact ones, can only answer retrospective questions.
        legacy = plan.prepare()
        first = legacy.attempts[a]
        out("run", "--once", first, "--uses", data, "--uses", data, "--instructions", "untracked",
            "--input", data, "tracked", "--output", "new", "--", "true")
        out("run", "--once", legacy.attempts[b], "--input", first, "new", "--output", "other", "--", "true")
        assert plan.observe(legacy.attempts).restored == (early, check)
        refused(lambda: legacy.observe())
        # Exit zero without a promised new file leaves a committed gap.
        single = h.isolate([edit], preserve=[a]).prepare()
        path.write_bytes(single.receipt())
        subprocess.run(single.command(a, ["true"], request=path, output="absent", instructions="untracked"), check=True)
        missing = single.observe()
        assert missing.starts[a].declarations == "unknown" and not missing.restored
        assert not single.progress().successful
        refused(lambda: single.successor(at=head()))
        assert single.status(path)["starts"][0]["gap"]
        assert single.plan_next(5).needs[a].blocked == ((a, "direct dependency"),)
        # A different file can still feed the downstream attempt. A
        # missing or unconfirmed file cannot, even with unlimited budget.
        def other_file(command, target):
            another = h.isolate([edit], preserve=[early, check, context_check]).with_inputs({a: [data]}).prepare()
            path.write_bytes(another.receipt())
            argv = another.command(a, command, request=path, files={data: "tracked"},
                                   instructions="untracked", output=target)
            return another, argv
        mismatch, argv = other_file(["cp", "untracked", "mismatch"], "mismatch")
        subprocess.run(argv, check=True)
        next_step = mismatch.plan_next(2)
        assert next_step.ready == (b, context) and set(next_step.potential) == {check, context_check}
        assert next_step.needs[early].blocked == ((a, "different output"),)
        refused(lambda: next_step.choose(early))
        assert next_step.choose(context_check).ready == (context,)
        failed, argv = other_file(["sh", "-c", "exit 17"], "missing")
        assert subprocess.run(argv).returncode == 17
        failed_offer = failed.plan_next(5)
        assert failed_offer.ready == (context,) and failed_offer.potential == (context_check,)
        assert failed_offer.needs[check].blocked == ((a, "missing output"),)
        gap_request, argv = other_file(["true"], "missing")
        subprocess.run(argv, check=True)
        assert gap_request.plan_next(5).needs[check].blocked == ((a, "incomplete evidence"),)
        late = h.isolate([edit], preserve=[a, early, check], costs={a: 3, b: 2}).prepare()
        path.write_bytes(late.receipt())
        cmd = late.command(a, ["sh", "-c", "echo ready; read x; exit 17"], request=path,
                           instructions="untracked", output="still absent")
        with subprocess.Popen(cmd, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as pending:
            assert pending.stdout.readline().strip() == "ready"
            middle = head()
            row, _ = late.status(path)["starts"]
            assert row["state"] == "recorded" and row["outcome"] is None
            inflight = late.progress(path, at=middle)
            assert inflight.unconfirmed == (a,) and inflight.outstanding == (b,) and not inflight.restored
            assert inflight.starts[a].support == "incomplete evidence"
            wait = late.plan_next(10, at=middle)
            assert not wait.selected and wait.needs[check].blocked == ((a, "unconfirmed attempt"),)
            blocked(cmd[:-3] + ["touch", "launched"])
            pending.communicate("done\n")
            assert pending.returncode == 17
        assert late.status(path)["starts"][0]["outcome"] == {"Exit": 17}
        assert late.status(path, at=middle)["starts"][0] == row


def check_fresh(binary, directory, parent, head, edit, data, a, b, first, second, good_a, good_b, diff_b,
                bad_a, bad_b, stale_b, gap_b, continued, failed, packet, given):
    with History.local(directory, binary=binary, at=parent) as h:
        plan = h.isolate([edit], preserve=[first, second])
        assert set(plan.starts) == {a, b}

        def observe(x, y):
            result = plan.observe({b: y, a: x}, at=head)
            cli = json.loads(subprocess.check_output([binary, "impact", "--offline", directory, "--json", edit,
                             "--since", parent, "--at", head, "--fresh", b, y, "--fresh", a, x]))
            assert set(cli["trial"]["restored"]) == set(result.restored)
            assert set(cli["affected"]) == {k for k in h.claims if result.after.status(k) == "reopened"}
            assert cli["incomplete"] == []
            for row in cli["trial"]["fresh"]:
                actual = result.starts[row["turn"]]
                assert actual.support == row["support"] and actual.instructions == row["instructions"]
                assert actual.output == row["output"] and actual.declarations == row["declarations"]
            return result

        single = h.isolate([edit], preserve=[first])
        assert single.handoffs(a) == (packet,)
        assert not h.isolate([packet], preserve=[first]).handoffs(a)
        assert not h.isolate([edit], preserve=[first], withhold=["bytes/" + packet]).handoffs(a)
        for invalid in ({}, {a: []}, {b: [packet]}, {a: [packet, packet]}, {a: [data]}, {a: [given]}):
            refused(lambda: single.with_inputs(invalid))
        enriched = single.with_inputs({a: single.handoffs(a)})
        assert h.check(enriched.receipt(), expected=enriched.question).inputs == ((a, packet),)
        refused(lambda: h.check(single.receipt(), expected=enriched.question))
        extra = single.observe({a: given}, at=head)
        assert not extra.restored and extra.starts[a].added_inputs == (packet,)
        actual = enriched.observe({a: given}, at=head)
        assert actual.starts[a].handoffs == (packet,) and actual.restored == (first,)
        assert actual.after.status(second) == "reopened"
        missed = enriched.observe({a: good_a}, at=head)
        assert missed.starts[a].missing_inputs == (packet,) and not missed.restored
        saved = actual.receipt()
        assert enriched.check(saved, attempts={a: given}, at=head).restored == (first,)
        refused(lambda: single.check(saved, attempts={a: given}, at=head))

        success = observe(good_a, good_b)
        assert success.restored == (first, second)
        assert success.starts[a].instructions == "same"
        assert success.starts[b].instructions == "unobserved"
        assert success.after.status(a) == success.after.status(b) == "reopened"
        assert set(success.trial.evidence) == {good_a, good_b}
        pairs = {a: good_a, b: good_b}
        saved = success.receipt()
        assert plan.check(saved, attempts=pairs, at=head).receipt() == saved
        refused(lambda: plan.check(saved.replace(b'independent', b'changed'), attempts=pairs, at=head))
        refused(lambda: plan.check(saved, attempts={**pairs, b: diff_b}, at=head))
        refused(lambda: h.isolate([edit], preserve=[first, second], costs={a: 3, b: 2})
                .check(saved, attempts=pairs, at=head))
        refused(lambda: plan.observe({a: good_a}))
        refused(lambda: plan.observe({a: good_a, b: good_a}))
        refused(lambda: replace(plan, cost=10).observe(pairs))
        blocked = h.isolate([edit], preserve=[first, second], withhold=[data]).observe(pairs, at=head)
        assert not blocked.restored and blocked.starts[a].support == "incomplete evidence"
        mismatch = observe(good_a, diff_b)
        assert mismatch.starts[b].support == "independent" and mismatch.starts[b].output == "different"
        assert mismatch.restored == (first,)
        wrong = observe(bad_a, bad_b)
        assert wrong.starts[a].instructions == "different" and wrong.starts[a].output == "same"
        assert wrong.starts[b].support == "blocked prerequisite" and not wrong.restored
        still = observe(continued, good_b)
        assert still.starts[a].continued_from == data and still.starts[a].missing_uses == (data,)
        assert not still.restored
        stale = observe(good_a, stale_b)
        assert stale.starts[b].added_inputs == (a,) and stale.starts[b].missing_inputs == (good_a,)
        assert stale.restored == (first,)
        for other in (gap_b, failed):
            unknown = observe(good_a, other)
            assert unknown.starts[b].declarations == "unknown" and unknown.restored == (first,)
        # Copying the same bytes alone answers a different question.
        with h.trial(bad_a, at=head) as trial:
            assert first in trial.evaluate(plan.original, replace=a).restored


def check_context(binary, directory, parent, a, b, c, mixed, file, trial):
    from itl import _encode
    from itl_share import Review
    with History.local(directory, binary=binary, at=parent) as h:
        assert h.conversation(c) == (a, b, c)
        assert h.conversation(mixed) == (a, b, mixed)
        receipt = "receipt/" + a
        assert h.continuations[b].receipt == receipt
        assert h.continuations[mixed].also_used
        groups = lambda n: "other" if n.id == b else "same"
        def split(end):
            return h.partition(h.conversation(end), group_by=groups, edits={"B": [b], "result": [receipt]})

        change = split(c)
        assert change.path(c, "B", original=True) == (b, c)
        assert not change.path(c, "B")
        assert change.path(c, "result") == (receipt, c)
        assert not change.exposed("result").intersection(h.choices)
        assert change.migration.status(c) == "reopened"
        assert h.isolate([receipt], preserve=[b]).starts == (b,)
        assert h.isolate([b], preserve=[c]).exposed == {b, mixed, file}
        assert h.isolate([b], preserve=[file]).bypass == (b, "bytes/" + b, file)
        refused(lambda: h.isolate([b], preserve=[mixed], costs={mixed: 1}))
        assert split(file).path(file, "B") == (b, "bytes/" + b, file)
        both = split(mixed)
        assert both.keep == (mixed,) and both.path(mixed, "B") == (b, mixed)
        refused(lambda: h.partition([a, c], group_by=groups))
        refused(lambda: h.check(_encode(dict(json.loads(both.receipt()), keep=[]))))
        with History.restore(h.export(), expected=h.pin, binary=binary) as peer:
            assert peer.conversation(c) == (a, b, c)
            assert peer.check(change.receipt(), expected=change.question).summary() == change.summary()
        assert h.reselect("listed", wait_all=True).impact.history.conversation(c) == (a, b, c)
        shared = Review(h.fork([b]), protect=[c])
        assert not any(k.encode() in shared.export(reveal=shared.slots) for k in (a, b, c))
        with h.trial(trial) as t:
            assert t.branch.conversation(trial) == (a, trial)
            assert t.branch.conversation(c) == h.conversation(c)
            assert t.evaluate(h.fork([b]), replace=c).after.status(c) == "reopened"


def check_sessions(binary):
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from session_review import alternatives, best, compare, digest, encode, fresh, replay, select_fresh

    assert len(list(alternatives("abcdef"))) == 31
    def turn(i, key, run, repo, **kwargs):
        return dict(id=key, run=run, generation=run, case="verification/projects/" + repo + "/pr",
                    repository=repo, position=i, **kwargs)
    def change(run):
        return dict(proposal=dict(stage="domain", generation=run, effort="medium"))
    turns = [turn(1, "a", "A", "x/a", branch=change("A")),
             turn(2, "resume", "A", "x/a", returned="first"),
             turn(3, "b", "B", "y/b", branch=change("B")),
             turn(4, "cite", "A", "x/a", returned="retry")]
    nodes = [Node("a", kind="phase"), Node("job/first", ["a"], kind="job"),
             Node("resume", ["a", "job/first"], kind="leg"), Node("job/retry", ["resume"], kind="job"),
             Node("b", ["resume"], kind="phase"), Node("cite", ["b", "job/retry"], kind="leg")]
    claims = [Claim("published", ["job/retry"], ["cite"])]
    with History(nodes, claims, revision="trial", binary=binary) as h, TemporaryDirectory() as tmp:
        folder = Path(tmp)
        session = dict(schema="itl-session/v1", history=h.pin, turns=turns, keep=[], edit="b",
                       citations={"published": dict(previousJob="first", job="retry", run="A")},
                       attempts={"job/first": dict(position=1, receiptPosition=2),
                                 "job/retry": dict(position=3, receiptPosition=4)},
                       comparison=json.loads(h.fork(["b"]).receipt()))
        study = compare(h, session)
        raw = encode(session)
        (folder / "session.json").write_bytes(raw)
        (folder / "publication.json").write_bytes(h.export())
        (folder / "partitions.json").write_bytes(encode(study))
        def check():
            return replay(folder, expected=digest(raw), binary=binary)[1]
        assert best(check())["affected"] == [1, 0]
        starts = fresh(h, session, binary=binary)
        isolated = select_fresh(starts, "outside")
        assert isolated["starts"] == [4] and isolated["cost"] == 1
        assert isolated["before"] == isolated["reopened"] == 1 and isolated["after"] == 0
        assert not isolated["rule"]
        assert select_fresh(starts, "1")["bypass"] == ["a", "job/first", "resume", "job/retry", "cite"]
        assert select_fresh(starts, "all")["cost"] is None
        refused(lambda: select_fresh(starts, "2"))
        used = fresh(h, dict(session, keep=["cite"]), binary=binary)
        assert select_fresh(used, "3")["bypass"] == ["b", "cite"]
        updated = [dict(t, case=t["case"] + "/assessments/a") if t["run"] == "A" else t for t in turns]
        marked = fresh(h, dict(session, turns=updated), binary=binary)
        assert select_fresh(marked, "outside")["rule"]
        assert best(study, limit=0) is None
        assert best(compare(h, dict(session, keep=["cite"]))) is None
        refused(lambda: compare(h, dict(session, citations={})))
        refused(lambda: compare(h, dict(session, turns=turns[:2] + turns[3:])))
        refused(lambda: compare(h, dict(session, attempts={})))
        (folder / "partitions.json").write_bytes(encode(dict(study, policies=[])))
        refused(check)
        (folder / "partitions.json").write_bytes(encode(study))
        session["attempts"]["job/retry"]["receiptPosition"] = 3
        refused(lambda: compare(h, session))
        (folder / "session.json").write_bytes(encode(session))
        refused(check)


def check_plans(binary):
    def artifact(key, parent):
        return Node(key, [parent], kind="artifact", sha256="a" * 64)

    nodes = [Node("setup"), artifact("common", "setup"), Node("left", ["common"]),
             Node("right", ["common"]), artifact("x", "left"), artifact("y", "right"),
             Node("copy", kind="artifact", sha256="a" * 64)]
    claims = [Claim("a", ["x"]), Claim("b", ["y"]), Claim("c", ["x", "y"]),
              Claim("d", ["x"], ["setup"]), Claim("e", [])]
    costs = {"common": 5, "x": 3, "y": 4}
    with History(nodes, claims, revision="parallel", binary=binary) as h:
        f = h.fork(["setup"])
        original = f.receipt()
        both = f.plan_matches(preserve=["a", "b"], costs=costs)
        assert both.outputs == ("common",) and both.cost == 5 and both.within_budget
        assert both.potential == ("a", "b", "c")
        assert both.receipt() == f.plan_matches(preserve=["b", "a"], costs=costs).receipt()
        assert both.receipt() != f.plan_matches(preserve=["a", "b"], costs=dict(costs, x=4)).receipt()
        targets = {"x", "y"}
        for flow in [(), both.flow[:-1], (("setup", "x", 5),), (("setup", "common", 6),)]:
            refused(lambda: _check_minimum(f, costs, targets, both.outputs, 5, flow))
        left = f.plan_matches(preserve=["a"], costs=costs, budget=2)
        assert left.cost == 3 and not left.within_budget and left.outputs == ("x",)
        split = h.fork(["setup", "left"]).plan_matches(preserve=["c"], costs=costs)
        assert split.outputs == ("x", "y") and split.cost == 7
        partial = h.fork(["setup"], replace={"x": "copy"})
        remaining = partial.plan_matches(preserve=["c"], costs=costs)
        assert remaining.cost == 4 and remaining.outputs == ("y",) and remaining.potential == ("b", "c")
        assert partial.plan_matches(preserve=["a"], costs=costs).cost == 0
        assert partial.plan_matches(preserve=["c"], costs={}).path == ("setup", "common", "right", "y")
        assert partial.plan_matches(preserve=["d"], costs=costs).path == ("setup",)
        # The old minimum of five would still have a feasible flow on the original graph.
        refused(lambda: _check_minimum(partial, costs, targets, both.outputs, 5, both.flow))
        refused(lambda: _check_minimum(partial, costs, targets, ("x",), 3, remaining.flow))
        assert h.fork().plan_matches(preserve=["c"], costs=costs).cost == 0
        for key in ["d", "e"]:
            blocked = f.plan_matches(preserve=[key], costs=costs)
            assert blocked.cost is None and key in blocked.blocked and not blocked.within_budget
        gap = h.fork(["setup"], withhold=["left"]).plan_matches(preserve=["a"], costs={"common": 3})
        assert "a" in gap.blocked and gap.cost is None
        assert gap.reason == "withheld" and gap.path == ("left", "x")
        direct = f.plan_matches(preserve=["d"], costs=costs)
        assert direct.path == ("setup",) and direct.reason == "uncovered edit"
        assert f.plan_matches(preserve=["e"], costs=costs).reason == "missing primary evidence"
        for prices in [{"x": True}, {"x": 0}, {"x": 2**32}, {"setup": 2}, {"absent": 1}]:
            refused(lambda: f.plan_matches(preserve=["a"], costs=prices))
        refused(lambda: f.plan_matches(preserve=["a"], costs=costs, budget=True))
        assert f.receipt() == original and f.status("a") == "reopened"


def check_study(binary):
    def output(key, *needs):
        return Node(key, needs, kind="artifact", sha256=sha256(key.encode()).hexdigest())
    steps = [Node("a"), Node("b"), output("x", "a"), output("y", "b"),
             Node("join", ["x", "y"]), output("file", "join"), Node("consumer", ["file"])]
    claims = [Claim("report", ["consumer"]), Claim("context", ["file"], ["join"]), Claim("empty", [])]
    with History(steps, claims, revision="common", binary=binary) as h:
        rows = {"left": h.fork(["a"]), "right": h.fork(["b"]), "control": h.fork()}
        costs = {"x": 3, "y": 4, "file": 5}
        def compare(rows=rows, keys=("report",), budget=5):
            return h.compare(rows, preserve=keys, costs=costs, budget=budget)
        study = compare()
        separate = [f.plan_matches(preserve=["report"], costs=costs) for f in rows.values()]
        assert [p.cost for p in separate] == [3, 4, 0]
        assert study.joint.outputs == ("file",) and study.joint.cost == 5 and study.joint.within_budget
        assert study.next_experiment().gains == {"left": 1, "right": 1, "control": 0}
        assert study.preview("file") == study.preview("x", "y") == {
            "control": (), "left": ("report",), "right": ("report",)}
        assert compare(budget=3).next_experiment().output == "x"
        assert compare(budget=2).next_experiment() is None
        assert not compare(budget=3).joint.within_budget
        assert compare(keys=h.claims).joint.blocked == ("empty",)
        assert compare(keys=["report", "context"]).joint.cost == 7
        raw = study.receipt()
        assert raw == compare(dict(reversed(list(rows.items())))).receipt()
        assert h.check(raw, expected=study.question).receipt() == raw
        swapped = dict(rows, right=rows["left"], left=rows["right"])
        refused(lambda: h.check(compare(swapped).receipt(), expected=study.question))
        refused(lambda: h.check(compare(budget=6).receipt(), expected=study.question))
        refused(lambda: h.check(raw.replace(b'"control":0', b'"control":1')))
        refused(lambda: study.preview("a"))
        refused(lambda: compare({}))
        refused(lambda: compare(dict(rows, bad=replace(rows["left"], first=frozenset()))))
        refused(lambda: compare(dict(rows, bad=h.fork(["x"]))))
        refused(lambda: compare(dict(rows, bad=h.fork(["a"], replace={"x": "y"}))))
        # A separate edit below the offered cut is invisible in first.
        more = compare(dict(rows, hidden=h.fork(["a", "consumer"]),
                            missing=h.fork(["a"], withhold=["x"])))
        assert more.joint.cost is None and more.joint.blocked == ("report",)
        assert more.preview("file")["hidden"] == more.preview("file")["missing"] == ()
        assert more.next_experiment().total == 2 and more.next_experiment().gains["missing"] == 0
        send = h._send
        def cheat(packet):
            answer = send(packet)
            if "singles" in packet:
                answer[0] += 1
            return answer
        h._send = cheat
        refused(compare)
        h._send = send


def check_reuse(binary):
    def file(key, needs=()):
        return Node(key, needs, kind="artifact", sha256="0"*64)

    steps = [Node("edit"), file("draft", ["edit"]), file("copy", ["draft"]), file("independent"),
             file("left", ["copy"]), file("right", ["copy"]), Node("human", ["edit", "draft"]),
             Node("different", kind="artifact", sha256="1"*64)]
    matches = [("copy", "independent"), ("draft", "right"), ("draft", "left")]
    with History(steps, [Claim("checked", ["draft"]), Claim("read", ["human"])], revision="test", binary=binary) as h:
        result = h.reuse(["edit"], matches=matches)
        assert result.impact.status("checked") == "supported" and result.impact.status("read") == "reopened"
        assert list(result.reasons()) == [("copy", "independent", "used"), ("draft", "left", "used"),
                                          ("draft", "right", "unneeded")]
        assert h.check(result.receipt(), expected=result.question).receipt() == result.receipt()
        assert h.reuse(["edit"], matches=reversed(matches)).receipt() == result.receipt()
        r = result.impact
        refused(lambda: replace(r, replacements=r.replacements * 2, transferred=r.transferred * 2).verify())
        less = h.reuse(["edit"], matches=matches[:-2]+matches[-1:])
        assert less.impact == result.impact and less.question != result.question
        refused(lambda: h.check(less.receipt(), expected=result.question))
        other = h.reuse(["edit"], matches=matches, withhold=["left"])
        assert other.impact.transferred == (("copy", "independent"), ("draft", "right"))
        assert ("draft", "left", "incomplete source") in other.reasons()
        for key in ("independent", "copy", "draft"):
            blocked = h.reuse(["edit"], matches=matches, withhold=[key])
            assert not blocked.impact.transferred and blocked.impact.status("checked") == "reopened"
        for pair in [("draft", "different"), ("copy", "independent"), ("copy", "absent"), ("copy", "edit")]:
            refused(lambda: h.reuse(["edit"], matches=matches+[pair]))

        # A valid, narrower answer still fails the maximality check.
        send = h._send
        def missing(packet):
            packet["reuse"]["replacements"] = []
            return send(packet)
        h._send = missing
        refused(lambda: h.reuse(["edit"], matches=matches))
        h._send = send


def check_allocation(binary):
    def file(name, *inputs):
        return Node(name, inputs, kind="artifact", sha256=sha256(name[:1].encode()).hexdigest())
    nodes = [Node("left"), Node("right"), file("x", "left"), file("y", "right"), file("x2"),
             Node("join", ["x", "y"]), file("report", "join"), Node("missing", gap="lost")]
    claims = [Claim("publish", ["report"]), Claim("audit", ["report"], ["join"]),
              Claim("incomplete", ["report", "missing"]), Claim("empty", [], ["join"])]
    with History(nodes, claims, revision="after", binary=binary) as h:
        costs = {"x": 3, "y": 4, "report": 5}
        rows = {"left": h.fork(["left"]), "right": h.fork(["right"])}
        def ask(budget, proposals=rows, prices=costs):
            return h.allocate(proposals, preserve=h.claims, costs=prices, budget=budget)
        assert ask(0).curve == ((0, 0),)
        small = ask(5)
        assert small.outputs == ("x",) and (small.cost, small.gain) == (3, 2)
        assert small.preview("report") == {"left": ("publish",), "right": ("publish",)}
        assert small.remaining("right", "audit") == ("uncovered edit", ("right", "y", "join", "report"))
        assert small.remaining("left", "audit") == (None, ())
        assert small.remaining("left", "incomplete") == ("lost", ("missing",))
        assert small.remaining("left", "empty") == ("missing primary evidence", ())
        # The matching source for x is already accepted on just one row.
        # In the other row y mismatched and remains a separate offer.
        returned = {"first": h.fork(["left", "right"], replace={"x": "x2"}),
                    "second": h.fork(["left", "right"], replace={"y": "x2"}),
                    "gap": h.fork(["left"], withhold=["y"]),
                    "still": h.fork(["left"], replace={"x": "x2"})}
        partial = ask(5, returned)
        assert partial.curve == ((0, 0), (4, 2))
        assert partial.potential == {"first": ("audit", "publish"), "second": (), "gap": (), "still": ()}
        assert partial.summary() == dict(total=16, supported=2, reopened=12, unknown=2, incomplete=10, potential=2)
        plan = ask(7, returned)
        assert plan.curve == ((0, 0), (4, 2), (7, 4))
        assert plan.outputs == ("x", "y") and plan.preview(*plan.outputs) == plan.potential
        assert plan.remaining("gap", "publish") == ("withheld", ("y", "join", "report"))
        assert plan.receipt() == ask(7, dict(reversed(list(returned.items())))).receipt()
        assert h.check(plan.receipt(), expected=plan.question).receipt() == plan.receipt()
        refused(lambda: h.check(partial.receipt(), expected=plan.question))
        refused(lambda: h.check(plan.receipt().replace(b'[4,2]', b'[3,2]')))
        refused(lambda: ask(4, dict(returned, gap=replace(returned["gap"], withheld=()))))
        refused(lambda: ask(4, {}))
        refused(lambda: ask(4, dict(rows, direct=h.fork(["report"]))))
        refused(lambda: ask(4, prices={"x": True}))
        refused(lambda: ask(4, prices={"left": 1}))
        for budget in (-1, 2**64, True):
            refused(lambda: ask(budget))
        send = h._send
        for key, fake in [("curve", [[0, 0], [2, 1], [4, 2], [7, 4]]),
                          ("outputs", [2, 2, 3]), ("outputs", [True, 3]), ("outputs", [6])]:
            def cheat(packet):
                result = send(packet)
                if "allocate" in packet:
                    result[key] = fake
                return result
            h._send = cheat
            refused(lambda: ask(7, returned))
        h._send = send


def check_supply(binary):
    from itl import Supply
    pin = sha256(b"one file").hexdigest()
    nodes = [Node("notes"), Node("left"), Node("right"), Node("extract", ["left"], kind="artifact", sha256=pin),
             Node("copy", kind="artifact", sha256=pin), Node("other", gap="missing"),
             Node("draft", ["notes"]), Node("file", ["draft"], kind="artifact", sha256=pin)]
    claims = [Claim("publish", ["file"]), Claim("context", ["file"], ["draft"])]
    with History(nodes, claims, revision="two sources", binary=binary) as h:
        rows = {k: h.fork(["notes", k]) for k in ("left", "right", "notes")}
        rows["missing"] = h.fork(["notes"], withhold=["extract"])
        rows["matched"] = h.fork(["notes", "left"], replace={"extract": "copy"})
        methods = {"slow": Supply("file", 4), "cached": Supply("file", 1, ["extract"]),
                   "blocked": Supply("file", 1, ["other"]), "right": Supply("file", 2, ["right"])}

        def run(budget, offers=methods, forecasts=rows):
            return h.allocate(forecasts, preserve=h.claims, offers=offers, budget=budget)

        plan = run(4)
        assert plan.curve == ((0, 0), (1, 3), (2, 4), (3, 5))
        assert plan.selected == ("cached", "right") and plan.outputs == ("file",)
        assert plan.gain == 5 and plan.cost == 3 and plan.summary()["total"] == 10
        assert plan.preview("slow") == plan.preview(*plan.selected) == plan.potential
        assert plan.remaining("left", "context")[1] == ("notes", "draft")
        assert plan.offers["cached"].blocked_by(rows["left"]) == ("extract",)
        assert plan.offers["cached"].blocked_by(rows["matched"]) == ()
        assert plan.offers["cached"].blocked_by(rows["missing"]) == ("extract",)
        assert not any(plan.preview("blocked").values())
        assert run(1).remaining("left", "publish")[1] == ("notes", "draft", "file")
        assert run(1).remaining("matched", "publish") == (None, ())
        raw = plan.receipt()
        assert h.check(raw, expected=plan.question).receipt() == raw
        assert run(4, dict(reversed(list(methods.items())))).receipt() == raw
        refused(lambda: h.check(raw.replace(b'"needs":["extract"]', b'"needs":[]')))
        supplied = run(4, dict(methods, cached=Supply("file", 1, ["extract", "copy"])))
        assert plan.selected == supplied.selected and plan.curve == supplied.curve
        refused(lambda: h.check(supplied.receipt(), expected=plan.question))
        refused(lambda: plan.preview("file"))
        refused(lambda: Supply("file", 1, ["left", "left"]))
        refused(lambda: Supply("file", False))
        refused(lambda: run(2, {"bad": Supply("file", 1, ["absent"])}))
        refused(lambda: run(2, {"bad": 1}))
        refused(lambda: h.allocate(rows, preserve=h.claims, budget=1, costs={}, offers=methods))
        # A hypothetical match cannot justify using a file during a new launch.
        blocked = run(3, {"cached": methods["cached"], "prepare": Supply("extract", 1)}, {"left": rows["left"]})
        assert not blocked.gain and not blocked.selected


def check_choices(binary):
    pin = sha256(b"ok").hexdigest()
    nodes = [Node(k) for k in ("a", "b", "pending", "failed", "other")]
    nodes.extend(Node("bytes/" + k, [k], kind="artifact", sha256=pin) for k in ("a", "b"))
    nodes.extend([Node("read", ["bytes/pick"]), Node("next", ["pick"])])
    choices = [Choice("pick", [("pending", "pending"), ("a", 2**64-1), ("b", 4),
                               ("failed", "rejected")], pass_bytes=True),
               Choice("later", [("other", 4), ("next", 2)]),
               Choice("no evidence", [("other", "missing")]),
               Choice("empty", [("failed", "rejected")])]
    claims = [Claim(k, [k]) for k in ("pick", "read", "next", "later", "no evidence", "empty")]
    with History(nodes, claims, revision="choices", choices=choices, binary=binary) as h:
        baseline = h.reselect()
        assert baseline.impact.status("no evidence") == "unknown"
        assert baseline.decisions["empty"].status == "same" and not baseline.impact.affected
        review = h.reselect("listed")
        assert review.decisions["pick"].proposed == "a"
        assert review.decisions["later"].status == "unknown"
        assert review.impact.status("read") == "supported"
        assert review.impact.status("next") == "reopened"
        assert review.impact.transferred == (("bytes/pick", "bytes/a"),)
        assert review.impact.first == {"pick"}
        assert h.reselect(ranks={"pick": {"a": 3}}).impact.affected == review.impact.affected
        tied = h.reselect(ranks={"pick": {"a": 4}})
        assert tied.decisions["pick"].tied == ("a", "b") and not tied.impact.transferred
        partial = h.reselect("listed", withhold=["failed"])
        assert partial.decisions["pick"].status == "unknown" and not partial.impact.transferred
        assert "read" in partial.impact.incomplete
        for rank in (True, -1, 2**64, "pending"):
            refused(lambda: h.reselect(ranks={"pick": {"a": rank}}))
        for key in ("absent", "pending", "failed"):
            refused(lambda: h.reselect(ranks={"pick": {key: 2}}))
        refused(lambda: h.reselect("last"))
        refused(lambda: Choice("id", [("x", 0), ("x", 1)]))
        refused(lambda: Choice("id", [("x", False)]))
        unbound = [replace(n, needs=()) if n.id == "bytes/a" else n for n in nodes]
        refused(lambda: History(unbound, claims, revision="bad", choices=choices, binary=binary))
        with History.restore(h.export(), expected=h.pin, binary=binary) as restored:
            for selection in (baseline, review, tied, partial):
                raw = selection.receipt()
                assert restored.check(raw).receipt() == raw
                refused(lambda: restored.check(raw + b" "))
            refused(lambda: restored.check(review.receipt().replace(b'"changed"', b'"same"')))
            refused(lambda: restored.check(baseline.receipt(), expected=review.question))
            refused(lambda: restored.check(review.impact.receipt(), expected=review.question))
            assert restored.check(tied.receipt(), expected=tied.question).question == tied.question


def check_chained_choices(binary):
    from itl_share import Review, read
    def artifact(key, needs, pin="a"):
        return Node("bytes/" + key, needs, kind="artifact", sha256=pin * 64)
    nodes = [Node("A"), Node("B"), artifact("A", ["A"]), artifact("B", ["B"]),
             Node("C", ["bytes/P"]), Node("D", ["bytes/P"]), artifact("C", ["C"]), artifact("D", ["D"]),
             Node("check", ["bytes/Q"]), Node("mixed", ["Q", "bytes/Q"])]
    picks = [Choice("Q", [("D", 2), ("C", 1)], pass_bytes=True),
             Choice("P", [("B", 2), ("A", 1)], pass_bytes=True)]
    claims = [Claim(k, [k]) for k in ("check", "mixed")]
    def history(inputs):
        return History(inputs, claims, choices=picks, revision="chain", binary=binary)
    with history(nodes) as h:
        old = h.reselect("listed", chain=False)
        new = h.reselect("listed")
        assert old.impact.status("check") == "reopened"
        assert new.impact.status("check") == "supported"
        assert new.impact.status("mixed") == "reopened"
        assert new.impact.transferred == (("bytes/P", "bytes/B"), ("bytes/Q", "bytes/D"))
        assert new.impact.first == {"P", "Q"}
        assert {n.id for n in new.impact.support("check")} == {
            "B", "bytes/B", "bytes/P", "D", "bytes/D", "bytes/Q", "check"}
        trace = new.explain("check")
        assert trace.status == "supported" and set(trace.decisions) == {"P", "Q"}
        assert set(trace.outputs) == {"bytes/P", "bytes/Q"} and not list(trace.checks())
        assert {n.id for n in trace.observations} == set(h.nodes) - {"mixed"}
        assert new.explain("mixed").status == "reopened"
        for result in [old, new]:
            assert h.check(result.receipt(), expected=result.question).receipt() == result.receipt()
        refused(lambda: h.check(old.receipt(), expected=new.question))
        assert not h.reselect("listed", withhold=["B"]).impact.transferred
        assert not h.reselect("listed", withhold=["bytes/B"]).impact.transferred
        assert h.reselect("listed", withhold=["D"]).impact.transferred == (("bytes/P", "bytes/B"),)
        assert new.impact.receipt() == h.fork(["P", "Q"], replace=dict(new.impact.transferred)).receipt()
        refused(lambda: h.fork(["P", "Q"], replace={"bytes/P": "bytes/D", "bytes/Q": "bytes/B"}))
        refused(lambda: replace(new.impact, replacements=(("bytes/P", "bytes/D"),)).verify())
        # A bad optimization that misses a restorable file must fail even
        # when its own (more conservative) graph is internally consistent.
        send = h._send
        def conservative(packet):
            data = send(packet)
            if "choices" in packet:
                data["transferred"].pop()
            return data
        h._send = conservative
        refused(lambda: h.reselect("listed"))
        h._send = send
    changed = [replace(n, needs=("P",)) if n.id == "D" else n for n in nodes]
    with history(changed) as mixed:
        review = mixed.reselect("listed")
        assert review.decisions["Q"].status == "unknown"
        assert review.impact.status("check") == "reopened"
    # The second transfer introduces the first target as a prerequisite
    # outside the protected claim's original ancestry.
    nodes = [Node("edit"), Node("other"), artifact("x", ["edit"]), artifact("y", ["other"]),
             artifact("a", ["bytes/y"]), Node("observation"), artifact("b", ["observation"])]
    with History(nodes, [Claim("file", ["bytes/x"])], revision="branch", binary=binary) as h:
        impact = h.fork(["edit", "other"], replace={"bytes/x": "bytes/a", "bytes/y": "bytes/b"}).verify()
        shared = Review(impact, protect=["file"])
        assert set(shared.slots) == h.nodes.keys()
        raw = shared.export(reveal=shared.slots.keys() - {"observation"})
        with read(raw, expected=shared.pin, binary=binary) as v:
            assert len(v.unverified) == 2
            assert "c0" in v.history.claims and v.impact.status("c0") == "reopened"
            assert v.summary()["selected"]["incomplete"] == 1
        with read(raw, expected=shared.pin, disclosures=[shared.disclose(["observation"])], binary=binary) as v:
            assert not v.unverified and v.impact.status("c0") == "supported"

    # B's new independent result makes a replacement for A available.
    # The original B would now seem clean, but that relies on A itself.
    from itl import _observe
    nodes = [Node("setup"), artifact("a", ["setup"]), artifact("b", ["bytes/a"]),
             artifact("other", ["bytes/b"]), artifact("new", [])]
    with History(nodes, [Claim("claim", ["bytes/a"])], revision="grounded", binary=binary) as h:
        before = h.fork(["setup"])
        offers = {"bytes/a": "bytes/other", "bytes/b": "bytes/new"}
        after, states = _observe(h, before, offers)
        assert after.status("claim") == "supported" and states["bytes/b"] == "supports source"
        assert {n.id for n in after.support("claim")} == {"bytes/a", "bytes/b", "bytes/new", "bytes/other"}
        assert h.check(after.receipt()).transferred == after.transferred
        refused(lambda: h.fork(["setup"], replace={"bytes/a": "bytes/other"}))
        blocked, _ = _observe(h, h.fork(["setup"], withhold=["bytes/new"]), offers)
        assert not blocked.transferred
        shared = Review(after, protect=["claim"])
        with read(shared.export(reveal=shared.slots), expected=shared.pin, binary=binary) as view:
            assert view.impact.status("c0") == "supported"
        with read(shared.export(reveal=shared.slots.keys() - {"bytes/new"}), expected=shared.pin,
                  binary=binary) as view:
            assert view.impact.status("c0") != "supported"


def check_outputs(binary):
    from itl import Output
    from itl_share import Review, read
    def file(name, *parents, pin="a"):
        return Node(name, parents, kind="artifact", sha256=pin*64)
    choice = Choice("pick", [("retry", 2), ("first", 1)], pass_bytes=True)
    nodes = [Node("first"), Node("retry"), file("bytes/first", "first"), file("bytes/retry", "retry", pin="b"),
             file("log", "first"), file("a", "first"), file("b", "retry"),
             file("x", "first"), file("y", "retry", "counts")]
    outputs = [Output("rows", "pick", {"first": "x", "retry": "y"}),
               Output("counts", "pick", {"first": "a", "retry": "b"}),
               Output("notes", "pick", {"first": "log"})]
    claims = [Claim(k, [k]) for k in ("pick", "bytes/pick", "counts", "rows", "notes")]
    claims.append(Claim("both", ["counts", "rows"], context=["pick"]))

    def history(files=outputs, steps=nodes):
        return History(steps, claims, revision="named", choices=[choice], outputs=files, binary=binary)

    with history() as h, History.restore(h.export(), expected=h.pin, binary=binary) as peer:
        assert json.loads(h.export())["schema"] == "itl-history/v4"
        assert all(f.status == "same" for f in h.reselect().outputs.values())
        result = h.reselect("listed")
        assert result.impact.transferred == (("counts", "b"), ("rows", "y"))
        assert result.impact.different == (("bytes/pick", "bytes/retry"),)
        assert result.impact.summary()["supported"] == 2 and result.impact.status("both") == "reopened"
        assert {k: f.status for k, f in result.outputs.items()} == {
            "counts": "matched", "rows": "matched", "notes": "unknown", "bytes/pick": "different"}
        assert result.outputs["notes"].proposed is None and result.outputs["rows"].previous == "x"
        assert peer.check(result.receipt(), expected=result.question).outputs == result.outputs
        assert h.reselect("listed", chain=False).impact.transferred == (("counts", "b"),)
        assert h.reselect("listed", withhold=["y"]).impact.transferred == (("counts", "b"),)
        assert not h.reselect("listed", withhold=["b"]).impact.transferred
        assert h.reselect("listed", withhold=["retry"]).decisions["pick"].status == "unknown"
        shared = Review(result.impact, protect=["counts"])
        assert set(shared.slots) == {"counts", "pick", "a", "b", "first", "retry"}
        with read(shared.export(reveal=shared.slots.keys() - {"b"}), expected=shared.pin, binary=binary) as partial:
            assert partial.unverified and partial.impact.status("c0") == "reopened"
        with history([*outputs[:-1], Output("notes", "pick", {})]) as missing:
            assert missing.reselect().impact.status("notes") == "unknown"
            refused(lambda: missing.check(result.receipt()))
    for bad in ({"retry": "x"}, {"first": "retry"}, {"first": "unknown"}, {"other": "a"}):
        refused(lambda: history(outputs + [Output("extra", "pick", bad)]))
    refused(lambda: Output("extra", "pick", [("first", "a"), ("first", "x")]))
    refused(lambda: history(outputs + [Output("extra", "wrong", {})]))
    refused(lambda: history(outputs + [Output("counts", "pick", {})]))
    # Files are evidence at a decision boundary. Even an indirect dependency
    # on a receipt arriving after that boundary cannot justify a transfer.
    pending = replace(choice, candidates=(("retry", "pending"), ("more", "pending"), ("first", 1)),
                      order="listed")
    arrivals = [Arrival("pick", k, "done/" + k, t, True) for k, t in [("retry", 2), ("more", 3)]]
    base = [Node(k) for k in ("retry", "more", "first")] + [Node(a.receipt, [a.candidate]) for a in arrivals]
    base += [Node("future", ["done/more"]), file("a", "first"), file("b", "retry", "done/retry"),
             file("bytes/first", "first"), file("bytes/retry", "retry", "done/retry")]
    def wait_history(steps):
        return History(steps, [Claim("count", ["counts"])], revision="late", choices=[pending],
                       outputs=[outputs[1]], arrivals=arrivals, binary=binary)
    with wait_history(base) as h:
        middle = h.reselect(wait_for={"pick": "retry"})
        assert middle.outputs["counts"].status == "matched"
        assert h.check(middle.receipt()).impact.status("count") == "supported"
        assert not h.reselect(wait_all=True, withhold=["done/retry"]).impact.transferred
    for name in ["a", "b", "bytes/first", "bytes/retry"]:
        refused(lambda: wait_history([replace(n, needs=n.needs + ("future",)) if n.id == name else n for n in base]))
    refused(lambda: wait_history([replace(n, needs=("retry",)) if n.id == "b" else n for n in base]))


def check_matching(binary):
    from itl import Output
    candidates = ["latest", "middle", "base"]
    pick = Choice("pick", list(zip(candidates, [3, 2, 1])))
    files = {"counts": "aaa", "data": "baa", "report": "bca"}
    nodes = [Node(k) for k in candidates] + [Node("config")]
    outputs = []
    for key, values in files.items():
        sources = {k: key + "/" + k for k in candidates}
        outputs.append(Output(key, "pick", sources))
        for k, value in zip(candidates, values):
            extra = ["config"] if k == "latest" and key == "data" else []
            nodes.append(Node(sources[k], [k, *extra], kind="artifact", sha256=value*64))
    claims = [Claim(k, [k]) for k in ("pick", *files)]

    def history(rows=outputs, choices=(pick,), steps=nodes):
        return History(steps, claims, revision="match", choices=choices, outputs=rows, binary=binary)
    with history() as h:
        counts = h.reselect("listed", require_match=["counts"])
        assert counts.decisions["pick"].proposed == "latest" and not counts.excluded["pick"]
        assert counts.impact.status("counts") == "supported" and counts.impact.status("data") == "reopened"
        data = h.reselect("listed", require_match=["data"])
        assert data.decisions["pick"].proposed == "middle"
        assert data.excluded == {"pick": {"latest": ("data",)}}
        assert data.outputs["report"].status == "different" and data.outputs["data"].status == "matched"
        assert "config" in data.impact.history.required(["pick"]) and "config" not in h.required(["pick"])
        trace = data.explain("counts")
        assert trace.status == "supported" and trace.outputs["counts"].status == "matched"
        assert trace.original["pick"].order == "earliest" and trace.proposed["pick"].order == "listed"
        assert trace.excluded == data.excluded
        assert {n.id for n in trace.observations} == {
            "counts", "counts/base", "counts/middle", "pick", "base", "middle", "latest",
            "data/latest", "data/middle", "data/base", "config"}
        assert [(x.candidate, x.output, x.status) for x in trace.checks()] == [
            ("latest", "data", "different"), ("middle", "data", "matched"), ("base", "data", "matched")]
        assert all(x.reference == "data/base" and x.source == "data/" + x.candidate for x in trace.checks())
        assert list(h.check(data.receipt()).explain("counts").checks()) == list(trace.checks())
        assert h.check(data.receipt(), expected=data.question).excluded == data.excluded
        refused(lambda: h.check(data.receipt(), expected=counts.question))
        refused(lambda: h.check(data.receipt().replace(b'"latest":["data"]', b'"latest":[]')))
        refused(lambda: h.reselect(require_match=["data/latest"]))
        both = h.reselect("listed", require_match=["report", "data"])
        assert both.excluded["pick"] == {"latest": ("data", "report"), "middle": ("report",)}
        assert both.decisions["pick"].status == "same" and both.impact.summary()["supported"] == 4
        assert h.reselect(ranks={"pick": {"middle": 1}}, require_match=["data"]).decisions["pick"].tied
        for k in ("config", "data/latest", "data/base", "data/middle"):
            gap = h.reselect("listed", require_match=["data"], withhold=[k])
            assert not gap.excluded and gap.decisions["pick"].status == "unknown"
            assert gap.impact.status("data") == "unknown" and not gap.impact.transferred
            trace = gap.explain("counts")
            assert trace.withheld == (k,) and trace.status == "unknown"
            assert [x.source for x in trace.checks() if x.status == "incomplete source"] == [
                k if k != "config" else "data/latest"]
            if k == "data/base":
                assert sum(x.status == "unavailable reference" for x in trace.checks()) == 2
            assert h.check(gap.receipt()).decisions == gap.decisions
        # A missing unexamined file cannot exclude a candidate.
        assert h.reselect("listed", require_match=["counts"], withhold=["config"]).decisions == counts.decisions
        send = h._send
        def drop(packet):
            result = send(packet)
            if "matching" in packet:
                result[0]["excluded"] = []
            return result
        h._send = drop
        refused(lambda: h.reselect("listed", require_match=["data"]))
    partial = Output("data", "pick", {"base": "data/base", "middle": "data/middle"})
    with history([outputs[0], partial, outputs[2]]) as h:
        review = h.reselect("listed", require_match=["data", "counts"])
        assert review.decisions["pick"].status == "unknown"
        trace = review.explain("report")
        assert trace.status == "unknown" and not trace.withheld
        missing, = [x for x in trace.checks() if x.status == "missing file"]
        assert (missing.choice, missing.candidate, missing.output, missing.source) == ("pick", "latest", "data", None)
    # A different choice can be the reason the guard cannot run.
    other = Choice("other", [("Y", 2), ("X", 1)])
    steps = [Node("X"), Node("Y")] + [replace(n, needs=["other"]) if n.id == "config" else n for n in nodes]
    with history(choices=[other, pick], steps=steps) as h:
        unresolved = h.reselect("listed", require_match=["data"])
        assert unresolved.decisions["pick"].status == "unknown" and not unresolved.excluded
        assert unresolved.impact.first == {"other"} and not unresolved.impact.transferred
        assert next(unresolved.explain("report").checks()).status == "changed source"


def check_arrivals(binary):
    names = ("preferred", "middle", "failed", "never", "first")
    nodes = [Node(k) for k in names] + [Node("done/" + k, [k]) for k in names[:-1]]
    for k, pin in [("first", "a"), ("middle", "a"), ("preferred", "b")]:
        nodes.append(Node("bytes/" + k, [k] + (["done/" + k] if k != "first" else []),
                          kind="artifact", sha256=pin * 64))
    nodes += [Node("read", ["bytes/cite"]), Node("review", ["cite"]), Node("both", ["cite", "bytes/cite"])]
    choices = [Choice("cite", [(k, "pending") for k in names[:-1]] + [("first", 5)], "listed", pass_bytes=True),
               Choice("another", [("middle", "pending"), ("first", 5)]),
               Choice("subsequent", [("middle", 7), ("first", 5)])]
    arrivals = [Arrival("cite", k, "done/" + k, at, k != "failed")
                for k, at in [("failed", 8), ("middle", 7), ("preferred", 9)]]
    arrivals.append(replace(arrivals[1], choice="another"))
    claims = [Claim(k, [k]) for k in ("read", "review", "both", "cite", "another", "subsequent")]

    def history(late, steps=nodes):
        return History(steps, claims, choices=choices, arrivals=late, revision="arrival-test", binary=binary)

    with history(arrivals) as h, History.restore(h.export(), expected=h.pin, binary=binary) as peer:
        def wait(k="failed", **kwargs):
            return h.reselect(wait_for={"cite": k}, **kwargs)
        middle = wait()
        w = middle.windows["cite"]
        assert w.through == 8 and w.remaining == ("preferred", "never")
        assert [a.candidate for a in w.observed] == ["middle", "failed"]
        assert middle.decisions["cite"].proposed == "middle"
        assert middle.impact.transferred == (("bytes/cite", "bytes/middle"),)
        assert middle.impact.status("read") == "supported"
        assert middle.impact.status("review") == middle.impact.status("both") == "reopened"
        assert "done/failed" in {n.id for n in middle.impact.support("review")}
        assert "done/preferred" not in {n.id for n in middle.impact.support("review")}
        assert "done/failed" not in h.required(["review"])
        trace = middle.explain("read")
        assert trace.windows == {"cite": w} and trace.decisions.keys() == {"cite"}
        assert dict(trace.original["cite"].candidates)["middle"] == "pending"
        assert dict(trace.proposed["cite"].candidates)["middle"] == 7
        assert {k.id for k in trace.observations if k.id.startswith("done/")} == {"done/failed", "done/middle"}
        guarded = h.reselect(wait_for={"cite": "preferred"}, require_match=["bytes/cite"])
        assert [(x.candidate, x.status) for x in guarded.explain("read").checks()] == [
            ("preferred", "different"), ("middle", "matched"), ("first", "matched")]
        assert guarded.excluded == {"cite": {"preferred": ("bytes/cite",)}}
        assert peer.check(guarded.receipt(), expected=guarded.question).decisions["cite"].proposed == "middle"
        assert guarded.impact.status("read") == "supported"
        assert h.reselect(wait_all=True, require_match=["bytes/cite"]).decisions["cite"].status == "unknown"
        assert wait("preferred").impact.different == (("bytes/cite", "bytes/preferred"),)
        assert wait("preferred").impact.status("read") == "reopened"
        assert wait("never").impact.status("read") == "unknown"
        assert h.reselect(wait_all=True).decisions["cite"].status == "unknown"
        assert wait(order="earliest").decisions["cite"].status == "same"
        assert wait(withhold=["done/preferred"]).decisions["cite"].status == "changed"
        gap = wait(withhold=["done/middle"])
        assert gap.decisions["cite"].status == gap.decisions["subsequent"].status == "unknown"
        assert gap.decisions["another"].status == "same" and not gap.impact.transferred
        assert not h.reselect(withhold=["done/middle"]).impact.incomplete.intersection({"cite", "another"})
        assert not h.reselect().impact.affected
        assert peer.check(middle.receipt(), expected=middle.question).receipt() == middle.receipt()
        assert peer.check(h.reselect(wait_all=True).receipt()).windows["cite"].through is None
        refused(lambda: peer.check(wait("middle").receipt(), expected=middle.question))
        refused(lambda: peer.check(middle.receipt().replace(b'"through":8', b'"through":9')))
        refused(lambda: wait("first"))
        refused(lambda: wait("missing"))
        refused(lambda: wait(ranks={"cite": {"first": 1}}))
        refused(lambda: wait(wait_all=True))
        refused(lambda: history(arrivals + arrivals[:1]))
        refused(lambda: history([replace(arrivals[0], at=5)]))
        refused(lambda: history([replace(arrivals[0], receipt="done/preferred")]))
        circular = [replace(n, needs=n.needs + ("cite",)) if n.id == "done/middle" else n for n in nodes]
        refused(lambda: history(arrivals, circular))
        later = [replace(n, needs=n.needs + ("done/preferred",)) if n.id == "done/middle" else n for n in nodes]
        refused(lambda: history(arrivals, later))
        shared = [Node("same", ["a", "b"]), Node("a"), Node("b")]
        refused(lambda: History(shared, [], choices=[Choice("pick", [("a", "pending"), ("b", "pending")])],
                                arrivals=[Arrival("pick", "a", "same", 1, True),
                                          Arrival("pick", "b", "same", 2, True)], revision="shared"))


def check_pick(binary, directory, pick, waiting, *heads):
    for at in heads:
        with History.local(directory, binary=binary, at=at) as h:
            for rule in ("listed", "earliest"):
                expected = json.loads(subprocess.check_output(
                    [binary, "impact", "--at", at, "--offline", directory, "--order", rule, "--json"]))
                comparison = h.reselect(rule)
                result = comparison.impact
                assert h.check(comparison.receipt()).receipt() == comparison.receipt()
                assert result.summary()["total"] == expected["total"]
                assert {k for k in h.claims if result.status(k) == "reopened"} == set(expected["affected"])
                assert result.status(waiting) == "unknown"
                assert result.summary()["incomplete"] == 1
                assert comparison.decisions[pick].proposed == expected["picks"][0]["proposed"]
                assert h.fork([waiting]).verify().status(pick) == "reopened"
                delayed = h.reselect(rule, wait_for={pick: waiting})
                pending = at == heads[0]
                assert (delayed.windows[pick].through is None) == pending
                assert delayed.decisions[pick].status == "unknown"
                assert not delayed.impact.transferred
                assert h.check(delayed.receipt(), expected=delayed.question).receipt() == delayed.receipt()
                waited = json.loads(subprocess.check_output(
                    [binary, "impact", "--at", at, "--offline", directory, "--order", rule, "--json",
                     "--wait", pick, waiting]))
                assert waited["picks"][0]["status"] == "unknown"
                assert waited["picks"][0]["wait"]["through"] == delayed.windows[pick].through
                assert {k for k in h.claims if delayed.impact.status(k) == "reopened"} == set(waited["affected"])
                assert len(waited["incomplete"]) == delayed.impact.summary()["incomplete"] == 4


def check_local(binary, archive, parent, head, setup, other, different, contaminated, helper):
    def cli(alt):
        args = [binary, "impact", setup, "--replace", alt, "--at", head, "--since", parent,
                "--offline", archive, "--json"]
        return json.loads(subprocess.check_output(args))

    with History.local(archive, at=parent, binary=binary) as history:
        before = history.fork([setup])
        expected = cli(other)
        check, cite = expected["trial"]["restored"]
        output = "bytes/" + setup
        study = history.compare({"setup": before, "both": history.fork([setup, check]),
                                 "control": history.fork(), "partial": history.fork([setup], withhold=[cite]),
                                 "missing": history.fork([setup], withhold=[setup])},
                                preserve=history.claims, costs={output: 1})
        assert study.next_experiment().total == 3
        with history.trial(other, at=head) as trial:
            forecast = before.plan_matches(preserve=[check, cite], costs={"bytes/" + setup: 1})
            finding = trial.evaluate(before, replace=setup)
            assert forecast.potential == finding.restored
            assert finding.restored == (check, cite)
            assert finding.unknown == tuple(expected["incomplete"])
            assert trial.evidence == tuple(expected["trial"]["evidence"])
            assert trial.excluded_starts == 2
            assert finding.after.summary()["total"] == expected["total"]
            assert all(finding.after.status(k) == "reopened" for k in expected["affected"])
            assert all(k not in history.nodes for k in trial.evidence)
            assert set(trial.evidence) <= {n.id for n in finding.after.support(cite)}
            raw = finding.receipt()
            replay = lambda blob: trial.check(blob, forecast=before, replace=setup)
            assert replay(raw).receipt() == raw
            refused(lambda: replay(raw + b" "))
            refused(lambda: trial.evaluate(before, replace=cite))
            assert trial.evaluate(before, replace=check).restored == (cite,)
            both = history.fork([setup, check])
            assert not trial.evaluate(both, replace=setup).restored
            refused(lambda: trial.check(raw, forecast=both, replace=setup))
            omitted = history.fork([setup], withhold=[cite])
            partial = trial.evaluate(omitted, replace=setup)
            assert partial.restored == (check,) and cite in partial.unknown
            result = study.observe(trial, output=output)
            assert set(result.results["setup"].restored) == {check, cite}
            assert result.results["setup"].unknown == finding.unknown
            assert result.results["setup"].after.receipt() == finding.after.receipt()
            assert result.results["both"].status == "matched" and not result.results["both"].restored
            assert result.results["control"].status == "unaffected"
            assert result.results["missing"].status == "incomplete reference"
            assert result.results["partial"].restored == (check,)
            saved = result.receipt()
            assert study.check(saved, trial=trial, output=output).receipt() == saved
            refused(lambda: study.check(saved.replace(b"matched", b"different"), trial=trial, output=output))
            refused(lambda: study.observe(trial, output="bytes/" + check))
        with history.trial(different, archive, at=head) as competing:
            refused(lambda: competing.check(raw, forecast=before, replace=setup))
            mismatch = competing.evaluate(before, replace=setup)
            assert mismatch.after.different and not mismatch.restored and not mismatch.unknown
            refused(lambda: study.check(saved, trial=competing, output=output))
            other_result = study.observe(competing, output=output)
            assert other_result.results["setup"].status == "different"
            assert not any(v.restored for v in other_result.results.values())
        for alt, status in [(contaminated, "changed source"), (helper, "missing output")]:
            with history.trial(alt, at=head) as invalid:
                result = study.observe(invalid, output=output)
                assert result.results["setup"].status == status
                assert not any(v.restored for v in result.results.values())
        report = "bytes/" + check
        paired = history.compare({"setup": before, "both": both}, preserve=[check, cite],
                                 costs={output: 2, report: 1})
        refused(lambda: history.trial([], at=head))
        refused(lambda: history.trial([other, other], at=head))
        with history.trial([different, other], at=head) as trial:
            assert trial.excluded_starts == 1 and set(trial.evidence) == {other, helper, different}
            refused(lambda: trial.evaluate(before, replace=setup))
            refused(lambda: paired.observe(trial, output=output))
            offers = {output: other, report: different}
            observed = paired.observe(trial, replace=offers)
            assert observed.results["setup"].statuses == {output: "matched", report: "redundant"}
            assert observed.results["both"].statuses == {output: "matched", report: "different"}
            assert observed.results["setup"].restored == tuple(sorted([check, cite]))
            assert not observed.results["both"].restored
            saved = observed.receipt()
            swapped = {output: different, report: other}
            refused(lambda: paired.check(saved, trial=trial, replace=swapped))
            again = paired.observe(trial, replace=swapped)
            assert all(r.restored == (cite,) for r in again.results.values())
            send = trial.branch._send
            def drop(packet):
                if "offers" in packet:
                    packet["offers"]["replacements"] = []
                return send(packet)
            trial.branch._send = drop
            refused(lambda: paired.observe(trial, replace=offers))
            trial.branch._send = send
        assert paired.allocate(2).curve == ((0, 0), (1, 2))
        # The branch is closed. Only one remaining citation could use
        # another independent report. Its original check remains edited.
        additional = observed.allocate(1, costs={report: 1})
        assert additional.potential == {"both": (cite,), "setup": ()}
        from itl import Supply
        guarded = observed.allocate(4, offers={"needs original": Supply(report, 1, [setup]),
                                               "needs file": Supply(report, 3, [output])})
        assert guarded.selected == ("needs file",) and guarded.potential == additional.potential
        with history.trial([other, different], at=head) as trial:
            assert trial.branch.check(additional.receipt(), expected=additional.question).gain == 1
            assert paired.check(saved, trial=trial, replace=offers).receipt() == saved
        with history.trial(other, at=head) as trial:
            # One observed file may correspond to multiple original outputs.
            observed = paired.observe(trial, replace={output: other, report: other})
            assert observed.results["both"].restored == (cite,)
            assert observed.results["setup"].statuses[report] == "redundant"
        assert before.receipt() == history.fork([setup]).receipt()
        false_parent = History(history.nodes.values(), [], revision=parent, binary=binary)
        refused(lambda: false_parent.trial(other, archive, at=head))




def check_returns(binary, directory, parent, first, last, left, right, report, publish, human,
                  from_left, different, missing, extra, from_right, later, hidden):
    from itl import Supply
    file = "bytes/" + report
    with History.local(directory, at=parent, binary=binary) as h:
        forecasts = {"left": h.fork([left]), "right": h.fork([right]), "review": h.fork([report]),
                     "control": h.fork(), "gap": h.fork([report], withhold=[publish]),
                     "hidden": h.fork([report], withhold=[file])}
        methods = {"extract": Supply(file, 1, ["bytes/" + left]), "result": Supply(file, 1, [right])}
        plan = h.allocate(forecasts, preserve=[publish, human], budget=2, offers=methods)
        assert plan.selected == ("extract", "result") and plan.gain == 3
        saved = plan.receipt()
        joint = {"result": from_right, "extract": from_left}
        good = plan.observe(joint, at=first)
        assert good.summary() == dict(total=12, supported=5, reopened=6, unknown=1, incomplete=2,
                                      restored=3, missed=0)
        assert good.results["gap"].unknown == (publish,)
        assert good.results["hidden"].status == "incomplete reference"
        assert good.results["control"].status == "unaffected"
        assert good.results["left"].statuses == {"extract": "changed source", "result": "matched"}
        assert good.results["right"].statuses == {"extract": "matched", "result": "changed source"}
        assert good.results["review"].status == "matched"
        assert good.results["review"].after.transferred == ((file, "bytes/" + from_left),)
        assert good.trial.excluded_starts == 3
        assert h.fork().verify().status(publish) == "supported"
    # The allocation and both trial branches can be used outside their with blocks.
    partial = plan.observe({"extract": from_left}, at=first)
    assert partial.gain == 2 and partial.missed["left"] == (publish,)
    assert partial.results["left"].statuses["result"] == "not submitted"
    assert plan.check(good.receipt(), attempts=joint, at=first).receipt() == good.receipt()
    refused(lambda: plan.check(partial.receipt(), attempts=joint, at=first))
    refused(lambda: plan.check(good.receipt(), attempts=joint, at=last))
    refused(lambda: plan.check(good.receipt().replace(b'"restored":3', b'"restored":2'), attempts=joint, at=first))
    refused(lambda: plan.observe({}, at=first))
    refused(lambda: plan.observe({"other": from_left}, at=first))
    refused(lambda: plan.observe(dict.fromkeys(joint, from_right), at=first))
    swapped = plan.observe({"extract": from_right, "result": from_left}, at=first)
    assert not swapped.gain and all(r.status == "input mismatch" for r in swapped.results.values())
    assert swapped.attempts["extract"].needs == (right,)
    for supplied, status in [(extra, "input mismatch"), (missing, "missing output"), (different, "different")]:
        result = plan.observe(dict(joint, result=supplied), at=first)
        assert result.gain == 2 and result.results["left"].statuses["result"] == status
    assert result.results["left"].after.different == ((file, "bytes/" + different),)
    retry = result.allocate(1, costs={file: 1})
    assert retry.gain == 1 and retry.potential["left"] == (publish,)
    recovered = retry.observe({file: later}, at=last)
    assert recovered.gain == 1 and recovered.summary()["supported"] == good.summary()["supported"]
    assert recovered.results["left"].after.transferred == ((file, "bytes/" + later),)
    assert recovered.results["right"].after.transferred == ((file, "bytes/" + from_left),)
    assert not recovered.results["left"].after.different
    assert recovered.trial.evidence == (later,) and recovered.trial.excluded_starts == 1
    assert len(recovered.trial.branch.claims) == 5 and missing not in recovered.trial.branch.nodes
    refused(lambda: retry.observe({file: hidden}, at=last))
    assert plan.receipt() == saved
    with History.local(directory, at=parent, binary=binary) as peer:
        before = peer.check(saved, expected=plan.question)
        again = before.check(result.receipt(), attempts=dict(joint, result=different), at=first)
        following = again.allocate(1, costs={file: 1})
        following.check(recovered.receipt(), attempts={file: later}, at=last)


def check_caps(binary):
    # No linear price picks just the small group. It is the unique
    # optimum at a hard limit of one. The two groups share a claim.
    keys = ("small", "b", "c", "d", "free", "outside", "private")
    nodes = [Node(k) for k in keys] + [Node("review", ["b", "c"]), Node("missing", gap="gap")]
    claims = [Claim("one", ["small"], ["review"]), Claim("two", ["d"]), Claim("safe", ["private"]),
              Claim("unknown", ["missing"])]
    def group(n):
        return "big" if n.id in ("b", "c", "d") else n.id

    with History(nodes, claims, revision="budget", binary=binary) as h:
        def search(cap, **kwargs):
            return h.plan(keys, preserve=["safe"], group_by=group, keep=["outside"],
                          max_reopened=cap, **kwargs)

        one, two = search(1), search(2)
        assert one.curve == ((0, 1), (1, 2)) and two.curve == one.curve + ((2, 5),)
        assert one.allowed == {"small", "free"} and one.deferred == {"big"}
        assert one.candidate.changed == ("free", "small")
        assert two.candidate.status("safe") == "supported" and not two.unresolved
        assert two.candidate.summary()["reopened"] == 2 and two.candidate.summary()["unknown"] == 1
        assert search(2).receipt() == two.receipt() != search(3).receipt()
        failed = h.plan([], group_by=group, preserve=["unknown"], max_reopened=0)
        assert failed.unresolved == ("unknown",) and failed.curve == ((0, 0),)
        excluded = h.plan(["small", "b"], group_by=group, preserve=[], eligible=keys, max_reopened=2)
        assert excluded.conflicts["big"] == ("b", "c") and excluded.allowed == {"small"}
        for cap in (True, -1, 2**32, 1.0):
            refused(lambda: search(cap))

        # A forged objective or a different feasible group must fail.
        send = h._send
        def changed_result(packet):
            result = send(packet)
            if "limit" in packet:
                result.update(tamper)
            return result
        h._send = changed_result
        for tamper in ({"curve": [[0, 1]]}, {"selected": []}, {"selected": [-1]}):
            refused(lambda: search(1))
        h._send = send

    keys = [str(i) for i in range(600)]
    with History([Node(k) for k in keys], [Claim(k, [k]) for k in keys],
                 revision="many", binary=binary) as h:
        plan = h.plan(keys, group_by=lambda n: n.id, preserve=[], max_reopened=421)
        assert plan.curve == tuple((i, i) for i in range(422))


def check_exported_limits(binary):
    from itl import _encode
    from pathlib import Path
    from replay_limits import check
    from tempfile import TemporaryDirectory
    steps = [Node(k) for k in ("a", "b", "c")]
    claims = [Claim("protected", ["b"], verdict="refuted"), Claim("effect", ["c"])]
    with History(steps, claims, revision="trial", binary=binary) as h, TemporaryDirectory() as temp:
        folder = Path(temp)
        (folder / "history.json").write_bytes(h.export())
        rules = []
        for limit in [0, 1]:
            plan = h.plan(h.nodes, preserve=["protected"], group_by=lambda n: n.id, max_reopened=limit)
            rules.append(dict(limit=limit, source="raise AssertionError()", plan=json.loads(plan.receipt())))
        doc = dict(schema="factory-limits/v1", parent=h.pin, proposed=list(h.nodes), preserve=["protected"],
                   eligible=[[k, k, 1] for k in h.nodes], keep=[], rules=rules)
        def replay(data, cap=None):
            raw = _encode(data)
            (folder / "limits.json").write_bytes(raw)
            return check(folder, expected=sha256(raw).hexdigest(), limit=cap, binary=binary)[0]
        assert replay(doc).candidate.changed == ("a", "c")
        assert replay(doc, 0).candidate.changed == ("a",)
        refused(lambda: check(folder, expected=h.pin, binary=binary))
        refused(lambda: replay(dict(doc, rules=rules[:1])))
        refused(lambda: replay(dict(doc, preserve=[])))
        rules[1]["plan"] = rules[0]["plan"]
        refused(lambda: replay(doc))


def check_order_inventory(binary):
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from review_order import compare, encode, replay, revision, waits
    def stamp(n):
        return f"1970-01-01T00:00:00.{n:06}+00:00"
    choices = [Choice("order", [("a", 4), ("b", 2)], order="listed")]
    source = dict(metrics={"order": 4}, collected={"order": {"a": 5, "b": 5}},
                  facts={k: dict(seconds=n, finished=stamp(n), collected=stamp(5))
                         for k, n in choices[0].candidates}, outside=13)
    with History([Node("a", kind="attempt"), Node("b", kind="attempt")], [Claim("order", ["order"])],
                 choices=choices, revision=revision(source), binary=binary) as h, TemporaryDirectory() as tmp:
        root = Path(tmp)
        def check():
            return replay(root, expected=h.pin, binary=binary)

        rows, first, collected = compare(h, source)
        (root / "history.json").write_bytes(h.export())
        (root / "evidence.json").write_bytes(encode(dict(source, rows=rows)))
        (root / "finish.json").write_bytes(first.receipt())
        (root / "collection.json").write_bytes(collected.receipt())
        restored, _, _ = check()
        assert restored == rows and rows["order"]["compatible"]
        assert first.impact.summary()["total"] == 1
        refused(lambda: replay(root, expected=h.pin, binary=binary, withhold=["b"]))
        (root / "finish.json").write_bytes(collected.receipt())
        refused(check)
        (root / "finish.json").write_bytes(first.receipt())
        (root / "evidence.json").write_bytes(encode(dict(source, rows=rows, outside=0)))
        refused(check)
        rows["order"]["compatible"] = False
        (root / "evidence.json").write_bytes(encode(dict(source, rows=rows)))
        refused(check)
        source["metrics"]["order"] = 2
        refused(lambda: compare(h, source))


    def attempt(start, finish, collected, pin):
        return dict(started=stamp(start), finished=stamp(finish), collected=stamp(collected),
                    seconds=finish, rowsSha256="a" * 64, executionSha256=pin * 64)

    source.update(waitRule="itl-first-completion/v1", metrics={"order": 4},
                  facts={"a": attempt(0, 4, 5, "a"), "b": attempt(1, 2, 5, "b")})
    with History([Node("a", kind="attempt"), Node("b", kind="attempt")], [Claim("order", ["order"])],
                 choices=choices, revision=revision(source), binary=binary) as h, TemporaryDirectory() as tmp:
        root = Path(tmp)
        rows, first, collected = compare(h, source)
        (root / "history.json").write_bytes(h.export())
        (root / "evidence.json").write_bytes(encode(dict(source, rows=rows)))
        (root / "finish.json").write_bytes(first.receipt())
        (root / "collection.json").write_bytes(collected.receipt())
        result = waits(h, source, binary=binary)
        (root / "waits.json").write_bytes(encode(result))
        assert replay(root, expected=h.pin, binary=binary)[0] == rows
        early = result["policies"]["finished/listed"]["cases"]["order"]
        assert early["previous"] == "b" and early["proposed"] == "a" and early["extraMicros"] == 2
        assert early["sameRows"] and not early["sameExecution"]
        assert not result["policies"]["collected/listed"]["cases"]["order"]["pending"]
        assert result["policies"]["finished/newest"]["cases"]["order"]["proposed"] == "b"
        partial = waits(h, source, binary=binary, withhold=["b"])
        assert all(item["cases"]["order"]["gap"] for item in partial["policies"].values())
        early["extraMicros"] = 1
        (root / "waits.json").write_bytes(encode(result))
        refused(lambda: replay(root, expected=h.pin, binary=binary))


def check_review_files(binary):
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from review_order import compare, digest, encode, replay, revision
    import review_files
    jobs = ["first", "second", "third"]
    choice = Choice("select", list(zip(jobs, (1, 2, 3))), order="listed")
    executions, facts = {}, {}
    for i, job in enumerate(jobs):
        row = dict(kind="finite", side="fix", outcome=i == 2)
        raw = encode(dict(job=job, rows=[dict(row, receipt=job)]))
        executions[job] = raw.decode()
        stamp = f"1970-01-01T00:00:00.{i+1:06}+00:00"
        facts[job] = dict(executionSha256=digest(raw), rowsSha256=digest(encode([row])), seconds=i,
                          finished=stamp, collected=stamp)
    source = dict(fileRule="itl-review-files/v1", facts=facts, metrics={"select": 0},
                  collected={"select": dict(choice.candidates)})
    with History([Node(k, kind="attempt") for k in jobs], [Claim("select", ["select"])],
                 choices=[choice], revision=revision(source), binary=binary) as h, TemporaryDirectory() as tmp:
        results = review_files.compare(h, source, executions, binary=binary)
        policies = results["policies"]
        def case(key):
            return policies[key]["cases"]["select"]
        assert case("last/counts")["first"]["fields"] == ["outcome"]
        assert case("last/counts")["files"]["finite"] == "different"
        assert case("last/rows")["proposed"] == case("second/any")["proposed"] == "second"
        assert case("last/rows")["files"]["literal"] == "different"
        assert case("last/rows")["excluded"] == {"third": ["rows"]}
        assert case("last/literal")["proposed"] == "first"
        inventory, _ = review_files.history(h, source, executions, binary=binary)
        with inventory:
            gap = review_files.prefer(inventory, require=["finite"], withhold=["third"])
            assert gap.decisions["select"].status == "unknown"
            refused(lambda: review_files.prefer(inventory, require=["unknown"]))
        folder = Path(tmp)
        rows, finish, collection = compare(h, source)
        for name, raw in dict(history=h.export(), finish=finish.receipt(), collection=collection.receipt(),
                              executions=encode(executions), files=encode(results),
                              evidence=encode(dict(source, rows=rows))).items():
            (folder / (name + ".json")).write_bytes(raw)
        def check():
            return replay(folder, expected=h.pin, binary=binary)
        assert check()[0] == rows
        for changed in (dict(executions, second=executions["third"]), dict(executions, extra=""),
                        {"first": executions["first"]}):
            (folder / "executions.json").write_bytes(encode(changed))
            refused(check)
        (folder / "executions.json").write_bytes(encode(executions))
        case("last/rows")["proposed"] = "third"
        (folder / "files.json").write_bytes(encode(results))
        refused(check)


def check_sharing(binary):
    from itl import _encode
    from itl_share import Review, read
    hidden = "private observation"
    steps = [Node("other"), Node("unrelated", gap="private unrelated"),
             Node(hidden, kind="private kind", basis="private source", sha256="e" * 64),
             Node("decide", [hidden, "edit"]), Node("edit")]
    claims = [Claim("private name", [hidden], ["decide"], "private verdict"), Claim("outside", ["other"])]
    with History(steps, claims, revision="private revision", omitted=7, opaque=2, binary=binary) as h:
        initial = h.fork(["edit", "other"])
        shared = Review(initial, protect=["private name"])
        reveal = ["edit", "decide"]
        raw = shared.export(reveal=reveal)
        more = shared.disclose([hidden])
        assert b"private" not in raw and b"e" * 64 not in raw and h.pin.encode() not in raw
        assert hidden.encode() not in more and b"private source" in more
        assert raw != Review(initial, protect=["private name"]).export(reveal=reveal)
        restored = Review.restore(h, shared.private(), expected=shared.pin)
        assert restored.export(reveal=reveal) == raw
        def inspect(blob=raw, **kwargs):
            return read(blob, expected=shared.pin, binary=binary, **kwargs)
        with inspect(evidence=shared.evidence(reveal)) as view:
            assert view.outside == dict(nodes=2, claims=1, changed=1, withheld=0, replacements=0)
            assert view.omitted == 7 and view.history.opaque == 2
            assert view.impact.status("c0") == "reopened" and view.summary()["selected"]["incomplete"] == 1
            assert view.hidden == {shared.slots[hidden]}
            assert {r["role"] for r in view.impact.explain("c0")} == {"evidence", "context"}
            assert next(view.impact.explain("c0"))["withheld"]
            kept = view.narrow(keep=view.impact.first)
            assert kept.impact.status("c0") == "unknown"
            refused(lambda: view.narrow(keep=view.hidden))
            other = view.narrow(keep=[])
        with inspect(disclosures=[more, more], evidence=shared.evidence(shared.slots)) as view:
            assert view.impact.summary()["context_only"] == 1 and not view.hidden
            assert view.narrow(keep=kept.keep).impact.status("c0") == "supported"
        after = restored.check(kept.receipt(), expected=kept.pin, revealed=reveal)
        assert after.status("private name") == "supported" and after.status("outside") == "reopened"
        refused(lambda: shared.check(kept.receipt(), expected=kept.pin, revealed=shared.slots))
        refused(lambda: shared.check(other.receipt(), expected=kept.pin, revealed=reveal))
        refused(lambda: shared.export(reveal=["other"]))
        refused(lambda: inspect(disclosures=[more], evidence=shared.evidence(reveal)))
        refused(lambda: inspect(disclosures=[more.replace(b"source", b"changed")]))
        refused(lambda: inspect(disclosures=[Review(h.fork(), protect=["outside"]).disclose([])]))
        refused(lambda: inspect(Review(h.fork(), protect=shared.protect).export()))
        data = json.loads(raw)
        data["openings"].clear()
        refused(lambda: inspect(_encode(data), evidence=shared.evidence(reveal)))
        data["scope"]["changed"].clear()
        refused(lambda: inspect(_encode(data)))
        data["scope"]["outside"]["claims"] = False
        refused(lambda: read(_encode(data), expected=sha256(_encode(data["scope"])).hexdigest()))
        refused(lambda: Review(h.fork(), protect=[]))

    # Two independent matches are needed. Withholding the first source
    # prevents verifying the second target through its old prerequisites.
    def file(key, parents):
        return Node(key, parents, kind="artifact", sha256="a"*64)
    steps = [Node("a"), Node("b"), file("x", ["a"]), file("y", ["b", "x"]),
             Node("trial"), file("alt", ["trial"]), file("alt2", [])]
    with History(steps, [Claim("ok", ["y"]), Claim("empty", [])], revision="test", binary=binary) as h:
        forecast = h.fork(["a", "b"], replace={"x": "alt", "y": "alt2"})
        shared = Review(forecast, protect=h.claims)
        raw = shared.export(reveal=shared.slots.keys() - {"trial"})
        with read(raw, expected=shared.pin, binary=binary) as view:
            assert len(view.unverified) == 2 and not view.impact.transferred
            assert view.impact.status("c0") == "reopened"
            assert view.impact.summary()["incomplete"] == 2
        with read(raw, expected=shared.pin, disclosures=[shared.disclose(["trial"])], binary=binary) as view:
            assert not view.unverified and len(view.impact.transferred) == 2
            assert view.impact.status("c0") == "supported" and view.impact.status("c1") == "unknown"
            proposal = view.narrow(keep=[])
            assert proposal.impact.status("c0") == "reopened" and not proposal.impact.replacements

    # A caller can supply metadata identical to the placeholder. The opened
    # set still belongs to the returned proposal, separately from its effects.
    secret = Node("private", kind="undisclosed", basis="withheld", gap="withheld")
    with History([secret], [Claim("x", [secret.id])], revision="duplicate", binary=binary) as h:
        shared = Review(h.fork(), protect=h.claims)
        with read(shared.export(), expected=shared.pin, binary=binary) as view:
            reply = view.narrow(keep=[])
            refused(lambda: shared.check(reply.receipt(), expected=reply.pin, revealed=[secret.id]))


if __name__ == "__main__":
    if len(sys.argv) == 2:
        check_order()
        check(sys.argv[1])
        check_partition(sys.argv[1])
        check_isolation(sys.argv[1])
        check_sessions(sys.argv[1])
        check_plans(sys.argv[1])
        check_study(sys.argv[1])
        check_allocation(sys.argv[1])
        check_reuse(sys.argv[1])
        check_supply(sys.argv[1])
        check_choices(sys.argv[1])
        check_arrivals(sys.argv[1])
        check_outputs(sys.argv[1])
        check_matching(sys.argv[1])
        check_chained_choices(sys.argv[1])
        check_sharing(sys.argv[1])
        check_caps(sys.argv[1])
        check_exported_limits(sys.argv[1])
        check_order_inventory(sys.argv[1])
        check_review_files(sys.argv[1])
    elif sys.argv[1] == "equal-cost":
        check_equal_cost(*sys.argv[2:])
    elif sys.argv[1] == "supplies":
        check_supplies(*sys.argv[2:])
    elif sys.argv[1] == "request":
        check_request(*sys.argv[2:])
    elif sys.argv[1] == "recovery":
        check_recovery(*sys.argv[2:])
    elif sys.argv[1] == "fresh":
        check_fresh(*sys.argv[2:])
    elif sys.argv[1] == "context":
        check_context(*sys.argv[2:])
    elif sys.argv[1] == "returns":
        check_returns(*sys.argv[2:])
    elif sys.argv[1] == "pick":
        check_pick(*sys.argv[2:])
    else:
        check_local(*sys.argv[1:])
