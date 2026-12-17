"""Cross-language contract run by the CLI adoption suite."""
from dataclasses import replace
from hashlib import sha256
import json
import subprocess
import sys

from itl import Claim, History, Node, _check_minimum


def refused(action):
    try:
        action()
    except ValueError:
        return
    raise AssertionError("comparison accepted invalid evidence")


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


def check_plans(binary):
    def artifact(key, parent):
        return Node(key, [parent], kind="artifact", sha256="a" * 64)

    nodes = [Node("setup"), artifact("common", "setup"), Node("left", ["common"]),
             Node("right", ["common"]), artifact("x", "left"), artifact("y", "right")]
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


def check_local(binary, archive, parent, head, setup, other, different):
    def cli(alt):
        args = [binary, "impact", setup, "--replace", alt, "--at", head, "--since", parent,
                "--offline", archive, "--json"]
        return json.loads(subprocess.check_output(args))

    with History.local(archive, at=parent, binary=binary) as history:
        before = history.fork([setup])
        expected = cli(other)
        check, cite = expected["trial"]["restored"]
        with history.trial(other, archive, at=head) as trial:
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
            refused(lambda: trial.evaluate(before, replace=check))
            both = history.fork([setup, check])
            assert not trial.evaluate(both, replace=setup).restored
            refused(lambda: trial.check(raw, forecast=both, replace=setup))
            omitted = history.fork([setup], withhold=[cite])
            partial = trial.evaluate(omitted, replace=setup)
            assert partial.restored == (check,) and cite in partial.unknown
        with history.trial(different, archive, at=head) as competing:
            refused(lambda: competing.check(raw, forecast=before, replace=setup))
            mismatch = competing.evaluate(before, replace=setup)
            assert mismatch.after.different and not mismatch.restored and not mismatch.unknown
        assert before.receipt() == history.fork([setup]).receipt()
        false_parent = History(history.nodes.values(), [], revision=parent, binary=binary)
        refused(lambda: false_parent.trial(other, archive, at=head))


if __name__ == "__main__":
    if len(sys.argv) == 2:
        check(sys.argv[1])
        check_plans(sys.argv[1])
    else:
        check_local(*sys.argv[1:])
