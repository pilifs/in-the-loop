"""Locate each publisher call on the worker graph without changing the signed JVM question indices."""
import json

from . import bundle, digest, encode, path_graph, question_scope

LINKS = "e07fe927b9e1456d725333aec63abb29e8fadb09cdfea21bf46887d185651a1d"


def _supplement(data, graph, rows, links):
    """A shared measurement job alone is insufficient. Check every registered setup input too."""
    if digest(encode(links)) != LINKS:
        raise ValueError("additional worker links differ from the December import")
    shared = {n["case"] for n in graph["nodes"].values() if n["kind"] == "phase" and "last" in n}
    extra = {}
    for link in links:
        i = link["index"]
        row = rows[i]
        doc = json.loads(data["reviews"][row["case"] + "/review.json"])
        if (i in extra or row["gap"] or row["retained"] or row["reused"] or row["case"] in shared
                or row["evidenceClass"] == "finite original JVM" or doc["planSha256"] != link["planSha256"]
                or any(link[k] != row[k] for k in ("job", "receiptSha256", "observationsSha256"))
                or not link["tasks"] or [(t["job"], t["task"]) for t in link["tasks"]] !=
                [(t["job"], t["task"]) for t in doc["setup"]["tasks"]]):
            raise ValueError("unexpected registration for a supplemental observation")
        keys = []
        for worker in [link, *link["tasks"]]:
            key = "job/" + worker["job"]
            fact = graph["nodes"][key]
            if fact["status"] != "passed" or fact["receiptSha256"] != worker["receiptSha256"]:
                raise ValueError("supplement differs from collected worker receipt")
            keys.append(key)
        extra[i] = sorted(set(keys))
    return extra


def bind(data, graph, rows, links):
    """Join by exact publication and question, retaining the outside cases on both sides."""
    if graph["revision"] != data["revision"] or graph["questionsTotal"] != len(rows):
        raise ValueError("worker history and publisher inventory differ")
    index = {(r["case"], r["id"]): i for i, r in enumerate(rows)}
    if len(index) != len(rows):
        raise ValueError("ambiguous question in publisher inventory")
    extra = _supplement(data, graph, rows, links)
    joined = [dict(r, linked=None, needs=extra.get(i, []), controlIndex=index.get((r["case"], r["control"])))
              for i, r in enumerate(rows)]
    for j, q in enumerate(graph["questions"]):
        row = joined[index[q["case"], q["id"]]]
        if row["needs"] or any(row[k] != q[k] for k in ("statement", "reviewSha256", "verdict")):
            raise ValueError("ambiguous question or different published assessment")
        if not row["gap"]:
            worker, = [w for w in q["workers"] if w["role"] == "measurement"]
            if any(row[k] != worker[k] for k in ("job", "receiptSha256")):
                raise ValueError("published observation belongs to another measurement")
        row.update(linked=j, needs=q["needs"])
    for row in joined:
        if row["gap"]:
            continue
        control = joined[row["controlIndex"]]
        if (not row["needs"] or row["needs"] != control["needs"] or any(row[k] != control[k] for k in
                ("job", "observationsSha256", "reviewSha256"))):
            raise ValueError("question and control require different worker evidence")
    return joined


def trace(graph, joined, ordered, time_rows):
    """Propagate forward, then invert independently to explain each affected question."""
    choice = graph["choices"][graph["selected"]]
    changed = choice["changed"]
    nodes = graph["nodes"]
    check = path_graph.consequences(dict(graph, questions=joined), ordered, changed)
    users = question_scope.consumers(nodes, ordered, joined, changed)
    causes = [[] for _ in joined]
    requests = []
    for job in time_rows:
        key = "job/" + job["id"]
        if key not in changed:
            continue
        for i in users[key]:
            causes[i].append(job["id"])
        requests.append(dict(id=job["id"], before=job["before"]["timeout"], after=job["after"]["timeout"],
                             users=users[key], recordedRequest=job["recordedRequest"],
                             candidateRequest=job["candidateRequest"]))
    if len(requests) != len(changed):
        raise ValueError("not every changed worker request has a time decision")
    rows, additional = [], []
    for i, (row, state) in enumerate(zip(joined, check["states"], strict=True)):
        j = row["linked"]
        if (bool(causes[i]) != (state == "blocked")
                or j is not None and state != choice["states"][j]):
            raise ValueError("worker paths disagree on a question's dependencies")
        if state == "blocked" and j is None:
            additional.append(i)
        rows.append(dict(row, state=state if row["needs"] else "unlinked", causes=causes[i]))
    return rows, requests, additional


def expansion(worker, publisher, rows, scope):
    """A declaration of impact only. No evidence or action is supplied by the return file."""
    extra = worker["additional"]
    if not extra and scope is None:
        return None
    if not extra:
        raise ValueError("this budget needs no additional scope")
    plan = dict(schema="factory-finite-scope/v1", pathsSha256=worker["pathsSha256"], linksSha256=LINKS,
                publisherSha256=publisher["comparisonSha256"],
                additional=[dict(index=i, case=rows[i]["case"], reviewSha256=rows[i]["reviewSha256"],
                                 id=rows[i]["id"], causes=rows[i]["causes"]) for i in extra])
    if scope is None:
        return plan
    bundle._check(scope, plan, "expanded worker scope")
    worker.update(expanded=True, additional=[], scope=plan)
    return None
