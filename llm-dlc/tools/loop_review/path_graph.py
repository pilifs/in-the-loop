"""Bind worker and launch inputs, then stop each path at its own first unsupported request."""
from collections import Counter

from . import admission, bundle, encode, gates, proof_fork
from .dependencies import Index


def _receipt(fact):
    if fact.get("gap"):
        return None
    hashes = {s["sha256"] for s in fact["sources"] if s["path"].endswith("/result.json")}
    if len(hashes) != 1 or not any(s["path"].endswith("/index.json") for s in fact["sources"]):
        raise ValueError(f"missing indexed result for {fact['id']}")
    sha, = hashes
    bundle._hex(sha)
    return sha


def _gates(nodes, history, data, facts):
    """A missing admission clock can still leave an unambiguous, explicitly named input."""
    declarations = data["gates"]
    _, rows = gates.context(dict(schema=admission.HISTORY, inputs=declarations, versions=data["versions"],
                                     history=history, promotion=None), None)
    superseded = {r["supersedes"] for r in declarations.values()}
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
                parent = facts[provider]
                finish = admission.clock(parent.get("finishedAt"))
                start = admission.clock(facts[row["id"]].get("startedAt"))
                if (provider in superseded or parent.get("status") != "passed" or not finish
                        or not start or finish >= start):
                    node["prerequisites"].append(dict(job=provider, by=None, basis=row["gap"]))
                    counts["unknown"] += 1
                    node["gap"] = node["gap"] or row["gap"]
                    continue
                basis = "declaration"
            node["prerequisites"].append(dict(job=edge["job"], by=provider, basis=basis))
            counts[basis] += 1
            node["needs"].append("job/" + provider)
    return dict(counts)


def _supply(nodes, data, facts):
    """Validate the entire declared range, including consumers without a worker result."""
    supply = data["supply"]
    consumers = supply["consumers"]
    expected = {k: v["readiness"] for k, v in data["gates"].items() if v["readiness"]}
    if [r["job"] for r in consumers] != sorted(expected):
        raise ValueError("incomplete readiness inventory")
    resolvers = {}
    matched = early = 0
    for record in consumers:
        key, links = record["job"], record["inputs"]
        node = nodes["job/" + key]
        node["inputs"] = links
        operations = [e["key"] for e in links]
        if len(operations) != expected[key] or operations != sorted(set(operations)):
            raise ValueError(f"ambiguous readiness dependencies for {key}")
        for link in links:
            bundle._hex(link["key"])
            if link["gap"]:
                if any(v is not None for k, v in link.items() if k not in ("key", "gap")):
                    raise ValueError("readiness gap claims supporting evidence")
                node["gap"] = node["gap"] or link["gap"]
                continue
            source = link["resolver"]
            if source not in facts:
                raise ValueError(f"unknown resolver for {key}")
            resolver = facts[source]
            bundle._hex(link["bundleSha256"])
            if link["basis"] == "output" or link["outputSha256"] is not None:
                bundle._hex(link["outputSha256"])
            if (resolver["purpose"] != "resolve" or resolver.get("status") != "passed" or not node["receiptSha256"]
                    or link["basis"] not in ("conclusion", "output") or resolvers.setdefault(source, link) != link):
                raise ValueError(f"inconsistent resolution for {key}")
            # The bundle can be laid before its producer finishes reporting and collecting.
            ready = admission.clock(link["receiptAt"])
            start, end = (admission.clock(resolver[k]) for k in ("startedAt", "finishedAt"))
            use = admission.clock(facts[key]["startedAt"])
            if not all((ready, start, end, use)):
                node["gap"] = node["gap"] or "missing readiness clock"
            elif not start <= ready <= min(end, use):
                raise ValueError(f"readiness clock contradicts use by {key}")
            else:
                early += use < end
                matched += 1
            node["needs"].append("job/" + source)
    return dict(declared=sum(expected.values()), consumers=len(consumers), resolvers=len(resolvers),
                matched=matched, early=early)


def _context(nodes, session):
    """Order starts and continuations, never entire runs. A waits, B starts, A resumes is acyclic."""
    previous = None
    for position, leg in enumerate(session, 1):
        run, index = leg["run"], leg["leg"]
        start = "phase/" + run
        phase = nodes[start]
        key = start
        if index > 1:
            key = f"leg/{run}/{index}"
            nodes[key] = dict(kind="leg", run=run, case=phase["case"], generation=phase["generation"],
                              stage=phase["stage"], start=leg["path"], gap=None, needs=[])
        node = nodes[key]
        node.update(position=position, leg=index, commit=leg["commit"])
        if previous:
            node["needs"].append(previous)
        previous = key
        phase["last"] = key


def _launches(nodes, proof, branch):
    report = proof_fork.review(proof, **(branch["proposal"] if branch is not None else {}))
    if branch is not None and encode(report["branch"]) != encode(branch):
        raise ValueError("proof fork differs from replay on this cohort")
    previous, changes = {}, {}
    for row in report["rows"]:
        key = "phase/" + row["run"]
        stage, gen = row["stage"], row["generation"]
        needs = [] if stage == "generate" else [previous[gen]]
        needs.extend("job/" + t["job"] for t in row.get("tasks", []))
        previous[gen] = key
        if row["outcome"] == "fresh":
            changes[key] = dict(after=None, steps=[])
        # Without a launch edit the choice is held fixed. Even an unobserved
        # choice cannot supply its old answer after one of its inputs changes.
        nodes[key] = dict(kind="phase", needs=needs, gap=row.get("gap") if branch is not None else None,
                          invocationGap=row.get("gap"), run=row["run"], stage=stage, case=row["case"],
                          generation=gen, start=row["start"], handoffSha256=row.get("handoffSha256"),
                          effort=row.get("invocation", {}).get("effort"),
                          proposedEffort=row.get("proposed", {}).get("effort"),
                          reportedCents=row.get("cost", {}).get("reportedCents"))
        if info := row.get("round"):
            nodes[key]["round"] = info
    _context(nodes, report.get("session", ()))
    for row in report["rows"]:
        for job in row["jobs"]:
            node = nodes["job/" + job["id"]]
            owner = "phase/" + row["run"]
            if boundary := job.get("boundary"):
                node["boundary"] = boundary
                if boundary["leg"] > 1:
                    owner = f"leg/{row['run']}/{boundary['leg']}"
                # jobs-N resumes the same run on its returned work. In this cohort
                # exactly one new sealed attempt is in the tree at each return.
                resume = nodes.get(f"leg/{row['run']}/{boundary['leg'] + 1}")
                if resume is not None:
                    if "returned" in resume or boundary["receiptPosition"] > resume["position"]:
                        raise ValueError("ambiguous or late worker result at session return")
                    resume["returned"] = job["id"]
                    resume["needs"].append("job/" + job["id"])
            node["needs"].append(owner)
    if any(n["kind"] == "leg" and not n.get("returned") for n in nodes.values()):
        raise ValueError("shared continuation lacks a matching worker result")
    return changes


def graph(history, sha, data, branch):
    proof, supply = data["proof"], data["supply"]
    if (data["schema"] != "factory-path-inputs/v1" or supply["schema"] != "factory-readiness-links/v1"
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
    for job in proof["jobs"]:
        k = job["id"]
        if k not in facts:
            raise ValueError(f"unknown proof job {k}")
        if (nodes["job/" + k]["receiptSha256"] != job["receiptSha256"]
                or any(job[f] != facts[k].get(f) for f in ("purpose", "attempt", "status", "sourceCommit", "wall"))
                or not job["gap"] and job["specSha256"] != facts[k]["specSha256"]):
            raise ValueError(f"proof job differs from time history for {k}")
    gates = _gates(nodes, history, data, facts)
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
    if "session" in proof:
        result["reconstructed"] = sum("round" in r for r in proof["launches"])
    return result, launches


def order(nodes):
    return Index(nodes)


def required(nodes, ordered, questions):
    """Every cited job and every known ancestor must retain its request, even if another root also changes."""
    direct = {key for q in questions for key in q["needs"]}
    return direct, ordered.required(direct)


def consequences(base, ordered, changed):
    nodes = base["nodes"]
    blocked, gaps, shadowed = set(), set(), set()
    missing = (key for key, row in nodes.items() if row["gap"])
    for key, mask in ordered.propagate(changed, missing):
        if mask & 1:
            blocked.add(key)
        if mask & 2:
            gaps.add(key)
        if mask & (1 << 8) and key in changed:
            shadowed.add(key)
    unknown = gaps - blocked
    states = []
    refuted = indirect = incomplete = publication_only = 0
    for q in base["questions"]:
        needed = q["needs"]
        for key in needed:
            if key not in ordered.ids:
                raise ValueError(f"unknown dependency {key}")
        if not blocked.isdisjoint(needed):
            states.append("blocked")
            refuted += q["verdict"] == "refuted"
            workers = [key for key in needed if key.startswith("job/")]
            indirect += not any(key in changed for key in workers)
            publication_only += blocked.isdisjoint(workers) and gaps.isdisjoint(workers)
            incomplete += not gaps.isdisjoint(needed)
        else:
            states.append("available" if gaps.isdisjoint(needed) else "unknown")
    counts = Counter(states)
    questions = dict(available=counts["available"], blocked=counts["blocked"], blockedRefutations=refuted,
                     unknown=counts["unknown"] + base["questionsTotal"] - len(states), indirect=indirect,
                     alreadyUnknown=incomplete)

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
        questions["publicationOnly"] = publication_only
        # Count a phase and its original charges once, even with several unsupported legs.
        priced = [n["round"] for k, n in nodes.items() if "round" in n and n.get("last", k) in blocked]
        phases.update(blockedMicros=sum(p["reportedMicros"] for p in priced), roundPhases=len(priced),
                      resumed=[k for k, n in nodes.items() if "last" in n and k not in blocked and n["last"] in blocked],
                      blockedLegs=sum(nodes[k]["kind"] == "leg" for k in blocked))
    return dict(changed=changed, blocked=sorted(blocked), unknown=sorted(unknown), shadowed=sorted(shadowed),
                states=states, summary=dict(jobs=jobs, phases=phases, questions=questions))
