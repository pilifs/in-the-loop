"""Bind worker and launch inputs, then stop each path at its own first unsupported request."""
from collections import Counter

from . import admission, budget_forks, bundle, encode, gates, native, projection, proof_fork
from .dependencies import Index, Projection, STATES

ORIGINAL = "factory-path-inputs/v1"
EXPANDED = "factory-path-inputs/v2"


def _receipt(fact):
    projection.check_result(fact)
    if fact.get("gap"):
        return None
    hashes = {s["sha256"] for s in fact["sources"] if s["path"].endswith("/result.json")}
    if len(hashes) != 1 or not any(s["path"].endswith("/index.json") for s in fact["sources"]):
        raise ValueError(f"missing indexed result for {fact['id']}")
    sha, = hashes
    bundle.unhex(sha)
    return sha


def _gates(nodes, history, data):
    """A missing admission clock can still leave an unambiguous, explicitly named input."""
    cohort = dict(schema=admission.HISTORY, inputs=data["gates"], versions=data["versions"],
                  history=history, promotion=None)
    _, rows = gates.context(cohort, None, declarations=True)
    counts = Counter()
    for row in rows:
        if row["violations"]:
            raise ValueError(f"prerequisite gate conflict for {row['id']}")
        node = nodes["job/" + row["id"]]
        for edge in row["needs"]:
            if not row["gap"]:
                provider = edge["by"]
                basis = "admission"
            else:
                provider = edge["job"]
                if not edge.get("declared"):
                    node["prerequisites"].append(dict(job=provider, by=None, basis=row["gap"]))
                    counts["unknown"] += 1
                    node["gap"] = node["gap"] or row["gap"]
                    continue
                basis = "declaration"
            node["prerequisites"].append(dict(job=edge["job"], by=provider, basis=basis))
            counts[basis] += 1
            node["needs"].append("job/" + provider)
    return dict(counts)


_LINK = {"key", "resolver", "bundleSha256", "receiptAt", "outputSha256", "basis", "gap"}


def _clock(value):
    return gates.tick(gates.clock(value))


def _handoffs(sources, uses):
    """Check the same partial order independently in the standalone reader."""
    if native.library():
        return native.query({"Handoffs": (sources, uses)})
    seen, findings = {}, []
    for source, commitment, ready, observed in uses:
        start, end = sources[source]
        lower = [t for t in (start, ready) if t is not None]
        upper = [t for t in (end, observed) if t is not None]
        if seen.setdefault(source, (commitment, ready)) != (commitment, ready):
            findings.append("Conflict")
        elif lower != sorted(lower) or lower and upper and max(lower) > min(upper):
            findings.append("Impossible")
        elif len(lower) + len(upper) < 4:
            findings.append("Gap")
        else:
            findings.append("Early" if observed < end else "Matched")
    return findings


def _supply(nodes, data, facts):
    """Check the entire inventory before adding any of its edges to the graph."""
    consumers = data["supply"]["consumers"]
    expected = {}
    for key, row in data["gates"].items():
        count = row.get("readiness")
        if type(count) is not int or count < 0:
            raise ValueError(f"invalid readiness count for {key}")
        if count:
            expected[key] = count
    if (not isinstance(consumers, list) or any(not isinstance(r, dict) for r in consumers)
            or [r.get("job") for r in consumers] != sorted(expected)):
        raise ValueError("incomplete readiness inventory")
    resolvers, commitments = {}, {}
    sources, uses, owners = [], [], []
    for record in consumers:
        key, links = record["job"], record.get("inputs")
        if key not in facts or "job/" + key not in nodes or not isinstance(links, list) or len(links) != expected[key]:
            raise ValueError(f"ambiguous readiness dependencies for {key}")
        previous = ""
        for link in links:
            if not isinstance(link, dict) or link.keys() != _LINK:
                raise ValueError(f"invalid readiness link for {key}")
            bundle.unhex(link["key"])
            if link["key"] <= previous:
                raise ValueError(f"ambiguous readiness dependencies for {key}")
            previous = link["key"]
            if link["gap"] is not None:
                if (not isinstance(link["gap"], str) or not link["gap"]
                        or any(v is not None for k, v in link.items() if k not in ("key", "gap"))):
                    raise ValueError("readiness gap claims supporting evidence")
                continue
            source = link["resolver"]
            if not isinstance(source, str) or source not in facts or "job/" + source not in nodes or source == key:
                raise ValueError(f"unknown or circular resolver for {key}")
            resolver = facts[source]
            bundle.unhex(link["bundleSha256"])
            if link["basis"] == "output" or link["outputSha256"] is not None:
                bundle.unhex(link["outputSha256"])
            if (resolver.get("gap") or resolver.get("purpose") != "resolve" or resolver.get("status") != "passed"
                    or not nodes["job/" + key].get("receiptSha256") or not nodes["job/" + source].get("receiptSha256")
                    or link["basis"] not in ("conclusion", "output")):
                raise ValueError(f"inconsistent resolution for {key}")
            if source not in resolvers:
                resolvers[source] = len(sources)
                sources.append((_clock(resolver.get("startedAt")), _clock(resolver.get("finishedAt"))))
            identity = (link["key"], link["bundleSha256"], link["outputSha256"], link["basis"], link["receiptAt"])
            ready = _clock(link["receiptAt"])
            owners.append(key)
            uses.append((resolvers[source], commitments.setdefault(identity, len(commitments)),
                         ready, _clock(facts[key].get("startedAt"))))

    findings = _handoffs(sources, uses)
    for key, finding in zip(owners, findings, strict=True):
        if finding == "Impossible":
            raise ValueError(f"readiness clock contradicts use by {key}")
        if finding not in ("Matched", "Early", "Gap"):
            raise ValueError(f"inconsistent resolution for {key}")

    decisions = iter(findings)
    for record in consumers:
        node = nodes["job/" + record["job"]]
        node["inputs"] = record["inputs"]
        for link in record["inputs"]:
            if link["gap"]:
                node["gap"] = node["gap"] or link["gap"]
                continue
            if next(decisions) == "Gap":
                node["gap"] = node["gap"] or "missing readiness clock"
            node["needs"].append("job/" + link["resolver"])
    early = findings.count("Early")
    return dict(declared=sum(expected.values()), consumers=len(consumers), resolvers=len(resolvers),
                matched=early + findings.count("Matched"), early=early)


def _launches(nodes, proof, branch):
    report, checked = proof_fork.replay(proof, **(branch["proposal"] if branch is not None else {}))
    if branch is not None and encode(report["branch"]) != encode(branch):
        raise ValueError("proof fork differs from replay on this cohort")
    # Keep exactly the edges that established the fork, then extend each
    # worker's existing prerequisite and readiness inputs with its producer.
    for key, node in checked.items():
        if node["kind"] == "job":
            nodes[key]["needs"].extend(node["needs"])
            if "boundary" in node:
                nodes[key]["boundary"] = node["boundary"]
        else:
            nodes[key] = node
    changes = {}
    for row in report["rows"]:
        key = "phase/" + row["run"]
        if row["outcome"] == "fresh":
            changes[key] = dict(after=None, steps=[])
        # Without a launch edit the choice is held fixed. Even an unobserved
        # choice cannot supply its old answer after one of its inputs changes.
        nodes[key].update(gap=row.get("gap") if branch is not None else None, invocationGap=row.get("gap"),
                          start=row["start"], handoffSha256=row.get("handoffSha256"),
                          effort=row.get("invocation", {}).get("effort"),
                          proposedEffort=row.get("proposed", {}).get("effort"),
                          reportedCents=row.get("cost", {}).get("reportedCents"))
        if info := row.get("round"):
            nodes[key]["round"] = info
    return changes


def graph(history, sha, data, branch):
    proof, supply = data["proof"], data["supply"]
    if (data["schema"] not in (ORIGINAL, EXPANDED) or ("finite" in data) != (data["schema"] == EXPANDED)
            or supply["schema"] != "factory-readiness-links/v1"
            or any(x["historySha256"] != sha or x["revision"] != history["revision"] for x in (proof, supply))
            or proof["jobsTotal"] != len(history["jobs"]) or not 0 < len(proof["questions"]) <= proof["questionsTotal"]):
        raise ValueError("path inputs differ from the time history")
    nodes = {}
    facts = {r["id"]: r for r in history["jobs"]}
    for key, r in facts.items():
        nodes["job/" + key] = dict(kind="job", id=key, needs=[], inputs=[], prerequisites=[], purpose=r.get("purpose"),
                                   startedAt=r.get("startedAt"), finishedAt=r.get("finishedAt"),
                                   status=r.get("status"), wall=r.get("wall"), before=r.get("timeout"),
                                   receiptSha256=_receipt(r), gap=r.get("gap"))
    fields = ("purpose", "attempt", "status", "sourceCommit", "wall")
    for job in proof["jobs"]:
        k = job["id"]
        if k not in facts:
            raise ValueError(f"unknown proof job {k}")
        if (nodes["job/" + k]["receiptSha256"] != job["receiptSha256"]
                or encode([job[f] for f in fields]) != encode([facts[k].get(f) for f in fields])
                or not job["gap"] and job["specSha256"] != facts[k]["specSha256"]):
            raise ValueError(f"proof job differs from time history for {k}")
    gates = _gates(nodes, history, data)
    counts = _supply(nodes, data, facts)
    launches = _launches(nodes, proof, branch)
    for node in nodes.values():
        node["needs"] = sorted(set(node["needs"]))
    questions = [dict(q, needs=sorted({"job/" + w["job"] for w in q["workers"]})) for q in proof["questions"]]
    for q in questions:
        if stamp := q.get("publication"):
            phase = nodes["phase/" + stamp["run"]]
            q["needs"].append(phase["last"])
    result = dict(nodes=nodes, questions=questions, questionsTotal=proof["questionsTotal"], gates=gates,
                  invocations=sum(not r.get("gap") for r in proof["launches"]),
                  supply=counts, branch=branch)
    if data["schema"] == EXPANDED:
        from . import finite_paths
        extra = finite_paths.supplement(result, data["finite"])
        result["finite"] = dict(publisherSha256=data["finite"]["publisherSha256"],
                                linksSha256=data["finite"]["linksSha256"], additional=len(extra))
        questions.extend(extra.values())
    if "session" in proof:
        result["reconstructed"] = sum("round" in r for r in proof["launches"])
    return result, launches


def order(nodes):
    return Index(nodes)


def required(nodes, ordered, questions):
    """Every cited job and every known ancestor must retain its request, even if another root also changes."""
    direct = {key for q in questions for key in q["needs"]}
    return direct, ordered.required(direct)


def _outputs(questions, ordered):
    outputs = []
    for q in questions:
        primary, context = [], []
        for k, i in zip(q["needs"], ordered.indices(q["needs"]), strict=True):
            (primary if k.startswith("job/") else context).append(i)
        outputs.append((primary, context, q.get("verdict") == "refuted"))
    return outputs


def question_counts(base, result):
    codes, counts = result["states"], result["counts"]
    if len(codes) != len(base["questions"]) or sum(codes.count(c) for c in STATES) != len(codes):
        raise ValueError("incomplete question inventory")
    linked = codes.count("A") + codes.count("B")
    questions = dict(available=codes.count("A"), blocked=codes.count("B"), blockedRefutations=counts["tagged"],
                     unknown=base["questionsTotal"] - linked, indirect=counts["indirect"],
                     alreadyUnknown=counts["incomplete"])
    if "reconstructed" in base:
        questions["publicationOnly"] = counts["context_only"]
    return questions


def project(nodes, questions, ordered):
    gaps = (key for key, row in nodes.items() if row["gap"])
    return Projection(ordered, _outputs(questions, ordered), gaps)


class Study(Index):
    """Compile after the baseline has fixed every missing worker request."""

    def __init__(self, base, *, reference=False):
        super().__init__(base["nodes"], reference=reference)
        self.base = base
        self.projection = project(base["nodes"], base["questions"], self)

    def compare(self, changed):
        return _summarize(self.base, self, changed, self.projection.trial(changed))


def consequences(base, ordered, changed):
    # Independent one-shot path for a different output inventory.
    missing = [key for key, row in base["nodes"].items() if row["gap"]]
    answer = ordered.impact(_outputs(base["questions"], ordered), changed, missing)
    return _summarize(base, ordered, changed, answer)


def _summarize(base, ordered, changed, answer):
    nodes = base["nodes"]
    vertices, result = answer
    blocked, unknown, shadowed = set(), set(), set()
    for key, code in zip(ordered.keys, vertices, strict=True):
        if code in ("B", "S"):
            blocked.add(key)
            if code == "S":
                shadowed.add(key)
        elif code == "U":
            unknown.add(key)
    questions = question_counts(base, result)
    states = list(map(STATES.__getitem__, result["states"]))

    def totals(kind):
        keys = {k for k, row in nodes.items() if row["kind"] == kind}
        return dict(changed=len(keys.intersection(changed)), dependent=len((keys & blocked) - changed.keys()),
                    unknown=len(keys & unknown), first=next((k for k in ordered if k in keys and k in changed
                                                             and k not in shadowed), None))

    jobs, phases = totals("job"), totals("phase")
    affected = [row for k, row in nodes.items() if k in blocked and row["kind"] == "job"]
    jobs.update(blockedPasses=sum(r["status"] == "passed" for r in affected),
                blockedSeconds=round(sum(r["wall"] or 0 for r in affected), 3),
                unmeasured=sum(r["wall"] is None for r in affected))
    phases["blockedCents"] = sum(nodes[k].get("reportedCents") or 0 for k in blocked)
    if "reconstructed" in base:
        # Count a phase and its original charges once, even with several unsupported legs.
        priced = [n["round"] for k, n in nodes.items() if "round" in n and n.get("last", k) in blocked]
        phases.update(blockedMicros=sum(p["reportedMicros"] for p in priced), roundPhases=len(priced),
                      resumed=[k for k, n in nodes.items() if "last" in n and k not in blocked and n["last"] in blocked],
                      blockedLegs=sum(nodes[k]["kind"] == "leg" for k in blocked))
    return dict(changed=changed, blocked=sorted(blocked), unknown=sorted(unknown), shadowed=sorted(shadowed),
                states=states, summary=dict(jobs=jobs, phases=phases, questions=questions))


class Sweep(budget_forks.Sweep):
    """Compare policy siblings against the same fixed launch choices and evidence."""

    def __init__(self, history, sha, data, pin, branch):
        super().__init__(history, sha)
        if self.base["summary"]["violations"]:
            raise ValueError("time rule violates recorded limits")
        self.pin = pin
        self.graph, self.launches = graph(history, sha, data, branch)
        nodes = self.graph["nodes"]
        self.missing = [k for k, row in nodes.items() if row["gap"]]
        self.scalar = Index(nodes, reference=True)
        self.outputs = _outputs(self.graph["questions"], self.scalar)
        if self.index is not None:
            self.ordered = order(nodes)
            self.binding = self.ordered.indices("job/" + k for k in self.names)

    def reference(self, report):
        changes = dict(self.launches)
        missing = list(self.missing)
        for row in report["rows"]:
            if row["open"]:
                changes["job/" + row["id"]] = None
            if not row.get("recordedRequest"):
                missing.append("job/" + row["id"])
        _, result = self.scalar.impact(self.outputs, changes, missing)
        return dict(super().reference(report), questions=question_counts(self.graph, result), states=result["states"])

    def compiled(self, trials):
        ids = self.ordered.indices
        answers = self.ordered.graph.impacts(self.index, self.binding, self.outputs, ids(self.launches),
                                             ids(self.missing), trials)
        return [dict(counts, questions=question_counts(self.graph, result), states=result["states"])
                for counts, result in answers]

    def report(self, changes, parent):
        report = super().report(changes, parent)
        report.update(schema="factory-path-sweep/v1", evidenceSha256=self.pin, branch=self.graph["branch"],
                      questions=[{k: q[k] for k in ("case", "id", "verdict")} for q in self.graph["questions"]])
        if "finite" in self.graph:
            report.update(schema="factory-path-sweep/v2", finite=self.graph["finite"])
        report["coverage"].update(vertices=len(self.graph["nodes"]), linkedQuestions=len(report["questions"]),
                                  questions=self.graph["questionsTotal"])
        return report
