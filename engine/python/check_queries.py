"""Cross-language contract run by the CLI adoption suite."""
from dataclasses import replace
from hashlib import sha256
import sys

from itl import Claim, History, Node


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


if __name__ == "__main__":
    check(sys.argv[1])
