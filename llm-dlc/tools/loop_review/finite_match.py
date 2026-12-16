"""Compare a budget fork to earlier experiments, keeping each receipt on its own branch."""
import json

from . import control_source, digest, encode, engine, files, impact, precision, prepared_test, proposal, review_reference, rules

# The publisher challenge names exactly these two imports. Each has its own
# original worker review and, for Tika, an intervening unsigned selection.
ORIGINS = {"hop-test.loop": ("hop", None), "tika-detector-test.loop": ("tika", "tika-prepared.json")}


def parent(example, basis):
    pin, key, _, attempt = review_reference.EXAMPLES[example]
    raw = review_reference.restore(review_reference._example(example + "-review.ref"), basis, pin)
    review = proposal.verify(raw, expected=pin, fingerprint=key, selected=attempt)
    if not review.summary["ok"]:
        raise ValueError("worker review failed its registered checks")
    return review


def context(target, job):
    """Compare the complete timed request, not the outer proposal or just its timeout.

    The witnessed implementation binds each step explicitly. A budget pick
    binds the job limit and derives every step using the pinned step rule.
    Verify each native request before comparing the common representation.
    """
    row, link = target.select(job, None)
    graph, fact = target.graph, row["evidence"]
    if job != fact["id"] or row["violations"] or row.get("drift") or not row["steps"]:
        raise ValueError("expected an exact reviewed worker request")
    for side, field in (("before", "recordedRequest"), ("after", "candidateRequest")):
        seconds = float(row[side]["timeout"])
        steps = [[s["index"], float(s[side])] for s in row["steps"]]
        if "number" in target.origin:
            expected = impact._request(fact, seconds, steps)
        else:
            derived = [[s["index"], float(rules.step_limit(seconds, engine._resources(s)))] for s in fact["steps"]]
            if encode(steps) != encode(derived):
                raise ValueError("budget pick has a different step limit")
            expected = engine.request(fact, seconds)
        if row[field] != expected:
            raise ValueError("worker request differs from its native encoding")
    return encode(dict(schema="factory-measurement-context/v1", history=graph["historySha256"],
                       dependencies=graph["evidenceSha256"], fact=fact, input=link,
                       before=row["before"]["timeout"], after=row["after"]["timeout"], steps=row["steps"]))


class Experiments:
    """Index the pinned publisher calls. Only open another signed worker review on a potential hit."""

    def __init__(self, basis, example, review, meta):
        self.basis, self.example, self.review = basis, example, review
        self.origins = {}
        self.cases = {}
        for name, pin in control_source.BRANCHES.items():
            source, _ = ORIGINS[name]
            packet, _ = files.unpack(review_reference._example(name), pin)
            journal, = packet["links"]["loopJournals"]
            request, = packet["links"]["loopRequests"]
            indices = [b["index"] for b in meta["branches"] if b["packetSha256"] == pin]
            if not indices or journal != review_reference.EXAMPLES[source][0]:
                raise ValueError("publisher comparison lacks the registered experiment")
            self.cases[name] = dict(example=source, originalJob=packet["original"], freshJob=packet["fact"]["id"],
                                    indices=indices, packetSha256=pin, journalSha256=journal, originRequest=request,
                                    originLinks=packet["links"], candidateRequest=None, contextSha256=None,
                                    observation=None)

    def _origin(self, name):
        if name not in self.origins:
            source, pick = ORIGINS[name]
            review = self.review if source == self.example else parent(source, self.basis)
            selection = precision.Planner(review).replay(json.loads(review_reference._example(pick))) if pick else None
            self.origins[name] = prepared_test.Target(review, selection)
        return self.origins[name]

    def compare(self, target, rows, requests, observe):
        candidates = {r["id"]: r["candidateRequest"] for r in requests}
        matches, answers = [], {}
        for name, case in self.cases.items():
            job = case["originalJob"]
            result = dict(case, candidateRequest=candidates.get(job))
            matches.append(result)
            causes = [rows[i]["causes"] for i in case["indices"]]
            if not any(causes):
                result.update(status="unrelated", reason="The original measurements remain available.")
                continue
            if job not in candidates or any(c != [job] for c in causes):
                result.update(status="blocked", reason="Another input changes. This run requires the original setup.")
                continue
            origin = self._origin(name)
            actual = context(target, job)
            if context(origin, job) != actual:
                result.update(status="blocked", reason="The worker request or its prepared inputs differ.")
                continue
            # Verify the unchanged packet against its original authorization.
            # The new rows must independently match every grade, control and direct dependency.
            observation, fresh = observe(origin, name)
            if set(fresh) != set(case["indices"]) or not answers.keys().isdisjoint(fresh):
                raise ValueError("ambiguous results for an observed question")
            answers.update(fresh)
            result.update(status="matched", reason="Same worker inputs, job limit and step limits.",
                          contextSha256=digest(actual), observation=observation)
        return matches, answers
