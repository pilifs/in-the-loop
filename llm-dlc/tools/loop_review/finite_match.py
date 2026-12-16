"""Compare a budget fork to earlier experiments, keeping each receipt on its own branch."""
import json
from pathlib import Path

from . import bundle, control_source, digest, encode, engine, files, impact, precision, prepared_test, proposal, review_reference, rules
from . import finite_answer, finite_forks, finite_paths, finite_worker

# The publisher challenge names exactly these two imports. Each has its own
# original worker review and, for Tika, an intervening unsigned selection.
ORIGINS = {"hop-test.loop": ("hop", None), "tika-detector-test.loop": ("tika", "tika-prepared.json")}
EXPERIMENT = "factory-finite-experiment/v1"


def save(path, report, branch, answer):
    """Export the original inputs, never a trusted cache of comparison results."""
    measurement = report["branch"]
    if not measurement["matched"] or measurement["replay"]["status"] != "checked":
        raise ValueError("reusable evidence requires a checked worker with matching readings")
    packet, _ = files.read(*branch)
    journal = Path(answer[0]).read_bytes()
    if (digest(encode(packet)) != measurement["packetSha256"]
            or digest(journal) != report["answer"]["journalSha256"]):
        raise ValueError("experiment inputs changed during export")
    return files.save(path, dict(schema=EXPERIMENT, pick=report["worker"]["pick"], packet=packet,
                                 journal=journal.decode("ascii"), witness=report["answer"]["witness"]))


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
        self.basis = basis
        self.parents = {example: review}
        self.origins = {}
        self.imports = {}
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

    def _parent(self, source):
        if source not in self.parents:
            self.parents[source] = parent(source, self.basis)
        return self.parents[source]

    def add(self, reference, publisher, menu):
        """Verify a portable experiment on its own authorization before considering any other pick."""
        path, pin = reference
        bundle._hex(pin)
        doc, _ = files.read(path, pin)
        if (digest(encode(doc)) != pin or set(doc) != {"schema", "pick", "packet", "journal", "witness"}
                or doc["schema"] != EXPERIMENT):
            raise ValueError("expected a canonical finite experiment")
        pick, packet = doc["pick"], doc["packet"]
        source, = [name for name, pins in review_reference.EXAMPLES.items() if pins[0] == pick["parentSha256"]]
        review = self._parent(source)
        if pick["parentSha256"] != menu.planner.parent:
            other = precision.Planner(review)
            if any(other.study.start[k] != menu.planner.study.start[k] for k in ("historySha256", "evidenceSha256")):
                raise ValueError("experiment refers to a different worker history")
            menu = finite_forks.Menu(other, menu.joined, menu.primary)
        selection = menu.replay(pick)
        rows, requests, _ = finite_paths.trace(selection.paths, menu.joined, menu.planner.study.ordered,
                                                selection.time["rows"])
        worker = finite_worker.target(review, selection, rows, requests)
        run, answers = finite_worker.attach(packet, digest(encode(packet)), worker, rows)
        if not run["matched"] or run["replay"]["status"] != "checked":
            raise ValueError("expected a checked experiment with matching worker readings")
        signed = doc["journal"].encode("ascii"), doc["witness"]
        answer = finite_answer.review(publisher, rows, run, packet, signed, None)
        for decision in answer["decisions"]:
            answers[decision["index"]].update(decision)
        job = run["originalJob"]
        if any(c["originalJob"] == job or c["freshJob"] == run["freshJob"] for c in self.cases.values()):
            raise ValueError("supply only one experiment per measurement and worker job")
        self.cases[pin] = dict(example=source, originalJob=job, freshJob=run["freshJob"], indices=run["indices"],
                               packetSha256=run["packetSha256"], journalSha256=worker.parent,
                               originRequest=run["candidateRequest"], originLinks=packet["links"],
                               contextSha256=None, observation=None, experimentSha256=pin, answer=answer)
        # Keep only the observation. Counts and omissions in the original replay describe its own pick.
        observation = {k: v for k, v in run.items() if k not in ("context", "matched", "replay")}
        self.imports[pin] = context(worker, job), observation, answers

    def _origin(self, name):
        if name not in self.origins:
            source, pick = ORIGINS[name]
            review = self._parent(source)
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
            actual = context(target, job)
            if name in self.imports:
                expected, observation, fresh = self.imports[name]
            else:
                origin = self._origin(name)
                expected = context(origin, job)
            if expected != actual:
                result.update(status="blocked", reason="The worker request or its prepared inputs differ.")
                continue
            if name in self.imports:
                # The same pinned publisher inventory fixes the registration, questions and controls.
                for i, decision in fresh.items():
                    rows[i].update(freshReason=decision["reason"])
            else:
                observation, fresh = observe(origin, name)
            if set(fresh) != set(case["indices"]) or not answers.keys().isdisjoint(fresh):
                raise ValueError("ambiguous results for an observed question")
            answers.update(fresh)
            result.update(status="matched", reason="Same worker inputs, job limit and step limits.",
                          contextSha256=digest(actual), observation=observation)
        return matches, answers
