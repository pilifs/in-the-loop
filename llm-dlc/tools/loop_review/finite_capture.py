"""Recover additional finite question links from the same collector history as the signed review."""
from . import ROOT, capture, claim_capture, digest, encode, impact
from .finite_paths import CLASSES, FIELDS


def _receipts(tree, history, jobs):
    facts = {r["id"]: r for r in history["jobs"]}
    if not jobs <= facts.keys():
        raise ValueError("supplemental worker absent from job history")
    sources = {key: claim_capture._single([s for s in facts[key]["sources"] if s["path"].endswith("/result.json")])
               for key in jobs}
    records = claim_capture._read(tree, {s["path"] for s in sources.values()})
    collectors = {}
    for key, source in sources.items():
        sha, result = records[source["path"]]
        fact = facts[key]
        if (sha != source["sha256"] or result["schema"] != "itl-job-result/v2" or result["id"] != key
                or not any(s["path"].endswith("/index.json") for s in fact["sources"])
                or result["sourceCommit"] != fact["sourceCommit"] or result["job"]["sha256"] != fact["specSha256"]
                or not result["status"] == fact["status"] == "passed" or result["fulfillment"]["state"] != "fulfilled"):
            raise ValueError(f"no matching fulfilled collector receipt for {key}")
        outputs = {item["path"]: item["sha256"] for item in result["outputs"]}
        if len(outputs) != len(result["outputs"]):
            raise ValueError(f"ambiguous collected output for {key}")
        collectors[key] = dict(outputs=outputs, source=result["sourceCommit"], fulfilled=True, sha=sha)
    return collectors


def collect(history, rows):
    """Check each additional public observation against its own plan, execution and setup jobs."""
    if digest(encode(history)) != impact.HISTORY:
        raise ValueError("expected the December factory history")
    return _links(capture.LocalTree(ROOT, impact.REVISION), history, rows)


def _links(tree, history, rows):
    added = [(i, r) for i, r in enumerate(rows) if not r["gap"] and r["evidenceClass"] in CLASSES]
    cases = {r["case"] for _, r in added}
    records = claim_capture._read(tree, {case + "/review.json" for case in cases}
                                 | {path for _, r in added
                                    for path in claim_capture._inputs(r["case"], r, evidence_class=r["evidenceClass"])[1]})
    jobs = {r["job"] for _, r in added}
    jobs.update(t["job"] for case in cases for t in records[case + "/handoff.json"][1]["tasks"])
    collectors = _receipts(tree, history, jobs)
    results = []
    for index, row in added:
        case = row["case"]
        sha, review = records[case + "/review.json"]
        q = claim_capture._single(review["qualifiedQuestions"], id=row["id"])
        if sha != row["reviewSha256"]:
            raise ValueError(f"review differs at {case}")
        try:
            link = claim_capture._link(case, review, q, records, collectors, evidence_class=row["evidenceClass"])
        except claim_capture.Gap as error:
            raise ValueError(f"{case} · {q['id']} · {error}") from error
        if (any(link[k] != row[k] for k in ("job", "receiptSha256", "observationsSha256", "deployment"))
                or any(collectors[r["job"]]["sha"] != r["receiptSha256"] for r in [link, *link["tasks"]])):
            raise ValueError(f"measurement or setup differs at {case}")
        results.append(dict(index=index, **{k: link[k] for k in FIELDS}))
    return results


def expand(history, inputs):
    """Capture the publisher inputs at the worker revision. Keep the original fork pin intact."""
    from . import controls, finite_paths, path_graph

    revision = history["revision"]
    if (inputs["schema"] != path_graph.ORIGINAL or inputs["proof"]["revision"] != revision
            or inputs["proof"]["historySha256"] != digest(encode(history))):
        raise ValueError("expected original dependencies for this history")
    data = controls._capture(revision)
    publisher = digest(encode(data))
    rows = controls.compare(data, publisher, set(), set())["rows"]
    links = _links(capture.LocalTree(ROOT, revision), history, rows)
    evidence = finite_paths.registrations(data, rows, links, publisher)
    graph, _ = path_graph.graph(history, inputs["proof"]["historySha256"], inputs, None)
    finite_paths.join(dict(graph, revision=revision), revision, rows, evidence)
    return dict(inputs, schema=path_graph.EXPANDED, finite=evidence)
