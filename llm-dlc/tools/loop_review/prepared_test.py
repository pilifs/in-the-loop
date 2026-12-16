"""Bind a separate, prepared test to a witnessed attempt or a fully replayed budget choice."""
import re

from . import bundle, digest, encode, engine, jvm_comparison, observation, question_scope

SCHEMA = "factory-prepared-test/v1"
PICK_TEST = "factory-prepared-test/v2"
PICK_JVM = "factory-jvm-comparison/v2"


class Target:
    """Keep a witnessed implementation and an unsigned choice as distinct sources of requests."""

    def __init__(self, review, selection=None):
        s = review.summary
        if not s["ok"] or not s.get("scoped"):
            raise ValueError("select a matching implementation from a complete question review")
        if s["scope"] == "all" and len(s["attempts"]) > 1:
            raise ValueError("select one registered implementation with --attempt")
        self.parent = s["transcriptSha256"]
        if selection is None:
            self.junit, self.jvm = SCHEMA, jvm_comparison.SCHEMA
            self.origin = dict(number=s["selected"])
            self.pins = dict(loopReviews=[s["attempts"][s["selected"] - 1]["reportSha256"]],
                             loopScopes=[review.evidence["scopeSha256"]])
            self.graph = review.report["paths"]
            self.rows = review.report["rows"]
            self.users = self.graph["scope"]["users"]
        else:
            self.junit, self.jvm = PICK_TEST, PICK_JVM
            pick = selection.paths["pick"]
            if pick["parentSha256"] != self.parent:
                raise ValueError("budget selection belongs to a different parent")
            sha = digest(encode(pick))
            self.origin = dict(pickSha256=sha)
            self.pins = dict(loopReviews=[selection.sha], loopPicks=[sha])
            self.graph = selection.paths
            self.rows = selection.time["rows"]
            self.users = selection.users
        if self.graph["branch"] is not None:
            raise ValueError("a worker test alone cannot implement a phase fork")

    def select(self, key, question):
        """A question identifies an occurrence only when there is exactly one changed input."""
        graph = self.graph
        choice = graph["choices"][graph["selected"]]
        if question:
            indices = set(question_scope.select(graph["questions"], [question]))
            causes = [k for k in choice["changed"] if not indices.isdisjoint(self.users[k])]
            if len(indices) != 1 or len(causes) != 1:
                raise ValueError("choose one question with a single changed input, or specify --job")
            key = causes[0].removeprefix("job/")
        node = "job/" + key
        if node not in choice["changed"] or node in choice["shadowed"]:
            raise ValueError("choose a changed worker request without another change upstream")
        fact = graph["nodes"][node]
        row = next(r for r in self.rows if r["id"] == key)
        if (not row["open"] or row["outcome"] != "intended" or fact["purpose"] != "test"
                or not self.users[node] or fact["gap"] or len(fact["inputs"]) != 1):
            raise ValueError("choose a changed test with a linked question and one known readiness input")
        link, = fact["inputs"]
        if link["gap"] or fact["needs"] != ["job/" + link["resolver"]] or fact["needs"][0] in choice["unknown"]:
            raise ValueError("the original test needs a supported readiness producer and no other dependencies")
        return row, link

    def schema(self, job):
        """A measured question requires the actual observations, even with valid test counts."""
        measured = any(w["job"] == job and w["role"] == "measurement"
                       for q in self.graph["questions"] for w in q["workers"])
        return self.jvm if measured else self.junit

    def binding(self, row, link):
        return dict(jobs=[row["id"]], loopJournals=[self.parent], **self.pins,
                    loopRequests=[row["candidateRequest"]], preparedBundles=[link["bundleSha256"]])


def _test(step, clock, job, index):
    """Only projected counts and identities cross the offline boundary."""
    for key in ("executed", "skipped", "errors", "failed", "reports", "minimum"):
        if type(step[key]) is not int or step[key] < 0:
            raise ValueError("invalid worker test counts")
    bundle._hex(step["revision"], 40)
    bundle._hex(step["logSha256"])
    if (not step["reports"] or not step["minimum"] or step["failed"] + step["errors"] > step["executed"]
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,159}", step["case"])
            or not re.fullmatch(r"[a-z0-9-]+", step["name"])
            or not re.fullmatch(r"verification/results/(?:[0-9]{4}/[0-9]{2}/[0-9]{2}/)?" + re.escape(job)
                                + fr"/logs/{index}-[a-z0-9-]+\.log", step["logPath"])
            or step["network"] != "none" or step["door"] != "closed"
            or type(step["exit"]) is not int or type(step["overran"]) is not bool or step["stoppedFor"] is not None
            or step["overran"] != clock.get("overranTimeout", step["overran"]) or clock.get("stoppedFor")
            or clock["index"] != index or not engine.number(clock["wall"])):
        raise ValueError("invalid worker test evidence")
    passed = (step["exit"] == 0 and step["executed"] >= step["minimum"] and not step["failed"] and not step["errors"])
    if step["status"] != ("passed" if passed else "failed"):
        raise ValueError("step status disagrees with test counts")


def verify(packet, target, *, expected_replay=None):
    """Check the separate claim about execution. Never feed it back into the original replay."""
    origin = {k: packet[k] for k in ("number", "pickSha256") if k in packet}
    if packet["schema"] != target.schema(packet["original"]) or encode(origin) != encode(target.origin):
        raise ValueError("prepared test belongs to another attempt, budget choice or evidence class")
    row, link = target.select(packet["original"], None)
    old, fact = row["evidence"], packet["fact"]
    key = fact["id"]
    if (encode(link) != encode(packet["input"]) or target.binding(row, link) != packet["links"]
            or fact["purpose"] != "test" or not observation.ID.fullmatch(key) or key == old["id"]
            or not fact["collectedAt"] or not re.fullmatch(re.escape(key) + r"\.[0-9]+\.[a-f0-9]+", fact["attempt"])
            or fact["sourceCommit"] != old["sourceCommit"] or fact["estimate"] != old["estimate"]
            or fact["timeout"] != row["after"]["timeout"] or fact["explicit"] != fact["timeout"]
            or not engine.number(fact["wall"]) or not row["steps"]):
        raise ValueError("prepared test belongs to a different request or context")
    bundle._hex(packet["revision"], 40)
    bundle._hex(fact["sourceCommit"], 40)
    bundle._hex(fact["runnerCommit"], 40)
    for pin in (packet["receiptSha256"], packet["indexSha256"], fact["specSha256"], fact["runnerDigest"]):
        bundle._hex(pin)
    gap, _, violations, _ = engine.baseline(fact)
    if gap or violations:
        raise ValueError("worker clocks do not reproduce the explicit budget")
    if packet["schema"] == target.jvm:
        comparison = jvm_comparison.compare(packet, target.graph, row)
        if expected_replay is not None and comparison["replaySha256"] != expected_replay:
            raise ValueError("finite replay differs from the supplied digest")
        return comparison
    if expected_replay is not None:
        raise ValueError("JUnit counts cannot supply a finite replay")
    tests = zip(packet["before"], packet["after"], row["steps"], old["steps"], fact["steps"], strict=True)
    for i, (before, after, decision, prior, fresh) in enumerate(tests, 1):
        if (any(before[k] != after[k] for k in ("case", "revision", "name", "minimum"))
                or decision["index"] != i or decision["after"] != fresh["timeout"]
                or decision["before"] == decision["after"] or fresh["explicit"] is not None):
            raise ValueError("test revision, promise or reviewed step limit differs")
        _test(before, prior, row["id"], i)
        _test(after, fresh, key, i)
    for stage, evidence in (("before", old), ("after", fact)):
        passed = all(s["status"] == "passed" for s in packet[stage])
        if evidence["status"] != ("passed" if passed else "failed"):
            raise ValueError("worker status disagrees with its steps")
    if packet["fulfillment"] != ("fulfilled" if fact["status"] == "passed" else "unfulfilled"):
        raise ValueError("worker fulfillment differs from its outcome")


def failed(packet, comparison):
    return (packet["fact"]["status"] != "passed"
            or comparison is not None and (not comparison["matched"] or comparison["replay"]["status"] != "checked"))


def describe(packet, *, source, comparison=None):
    fact = packet["fact"]
    origin = "checked against Git" if source else "pinned import, logs and source unchecked"
    label = "budget pick " + packet["pickSha256"] if "pickSha256" in packet else f"attempt {packet['number']}"
    print(f"Separate test · {label} · {origin}")
    print(f"  {fact['id']} · worker reported {fact['status']} · explicit threshold {fact['timeout']:g}s")
    if comparison is not None:
        step, = fact["steps"]
        print(f"  Comparison step · {step['wall']:g}s · overall {fact['wall']:g}s")
        print("  Collector", packet["revision"])
        return jvm_comparison.describe(comparison)
    for old, step, clock in zip(packet["before"], packet["after"], fact["steps"], strict=True):
        print(f"  {step['name']} · {step['revision'][:12]} · {old['executed']} → {step['executed']} executed · "
              f"{step['skipped']} skipped · {step['failed']} failed · {step['errors']} errors · {clock['wall']:g}s")
    print("  Collector", packet["revision"])
    print("  No deployment or replacement question verdict established.")
