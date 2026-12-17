"""Locate each publisher call on the worker graph without changing the signed JVM question indices."""
import json

from . import bundle, digest, encode, path_graph
from .dependencies import STATES

LINKS = "e07fe927b9e1456d725333aec63abb29e8fadb09cdfea21bf46887d185651a1d"

CLASSES = {"published test oracle", "configuration check", "packaged resource check", "optional contract audit"}
IDENTITY = ("case", "id", "reviewSha256", "statement", "verdict", "evidenceClass")
FIELDS = ("planSha256", "handoffSha256", "executionSha256", "observationsSha256", "job", "receiptSha256", "tasks")


def registrations(data, rows, links, publisher):
    """Retain only the published identities and their verified worker registrations."""
    records = []
    for link in links:
        i = link["index"]
        if type(i) is not int or not 0 <= i < len(rows):
            raise ValueError("invalid supplemental observation index")
        row = rows[i]
        doc = json.loads(data["reviews"][row["case"] + "/review.json"])
        if (row["gap"] or row["retained"] or row["reused"] or doc["planSha256"] != link["planSha256"]
                or any(link[k] != row[k] for k in ("job", "receiptSha256", "observationsSha256"))
                or not link["tasks"] or [(t["job"], t["task"]) for t in link["tasks"]] !=
                [(t["job"], t["task"]) for t in doc["setup"]["tasks"]]):
            raise ValueError("unexpected registration for a supplemental observation")
        records.append(dict(link, **{key: row[key] for key in IDENTITY}))
    return dict(publisherSha256=publisher, linksSha256=digest(encode(links)), records=records)


def supplement(graph, evidence):
    """Bind both views to identical measurement and setup receipts in inventory order."""
    if (type(evidence) is not dict or set(evidence) != {"publisherSha256", "linksSha256", "records"}
            or type(evidence["records"]) is not list):
        raise ValueError("invalid supplemental inventory")
    bundle.unhex(evidence["publisherSha256"])
    shared = {n["case"] for n in graph["nodes"].values() if n["kind"] == "phase" and "last" in n}
    seen = {(q["case"], q["id"]) for q in graph["questions"]}
    revisions = {q["case"]: q["reviewSha256"] for q in graph["questions"]}
    previous, additions, links = -1, {}, []
    for record in evidence["records"]:
        if not isinstance(record, dict) or set(record) != {*IDENTITY, *FIELDS, "index"}:
            raise ValueError("invalid supplemental registration")
        i, case, key = record["index"], record["case"], record["id"]
        if (type(i) is not int or not previous < i < graph["questionsTotal"]
                or not all(type(record[k]) is str and record[k] for k in IDENTITY)
                or case in shared or (case, key) in seen or record["evidenceClass"] not in CLASSES
                or revisions.setdefault(case, record["reviewSha256"]) != record["reviewSha256"]
                or record["verdict"] not in ("refuted", "established")
                or type(record["tasks"]) is not list or not record["tasks"]):
            raise ValueError("unbound or repeated supplemental observation")
        previous = i
        seen.add((case, key))
        for field in ("reviewSha256", "planSha256", "handoffSha256", "executionSha256", "observationsSha256"):
            bundle.unhex(record[field])
        links.append({k: record[k] for k in (*FIELDS, "index")})
        workers, needs = [], set()
        for worker in (record, *record["tasks"]):
            if worker is not record and (not isinstance(worker, dict) or set(worker) != {"task", "job", "receiptSha256"}
                                         or not isinstance(worker["task"], str) or not worker["task"]):
                raise ValueError("invalid supplemental setup task")
            bundle.unhex(worker["receiptSha256"])
            name = worker["job"]
            job = graph["nodes"].get("job/" + name) if type(name) is str else None
            if not job or job["status"] != "passed" or job["receiptSha256"] != worker["receiptSha256"]:
                raise ValueError("supplement differs from collected worker receipt")
            role = "measurement" if worker is record else "setup · " + worker["task"]
            workers.append(dict(job=name, role=role, receiptSha256=worker["receiptSha256"]))
            needs.add("job/" + name)
        additions[i] = dict({k: record[k] for k in IDENTITY}, workers=workers, needs=sorted(needs))
    if len(seen) > graph["questionsTotal"] or evidence["linksSha256"] != digest(encode(links)):
        raise ValueError("supplement differs from the registered inventory")
    return additions


def bind(data, graph, rows, links):
    """Join by exact publication and question, retaining the outside cases on both sides."""
    if digest(encode(links)) != LINKS:
        raise ValueError("additional worker links differ from the December import")
    from . import control_focus
    return join(graph, data["revision"], rows, registrations(data, rows, links, control_focus.INVENTORY))


def join(graph, revision, rows, evidence):
    """Check the supplemental publication against the existing questions and their controls."""
    if graph["revision"] != revision or graph["questionsTotal"] != len(rows):
        raise ValueError("worker history and publisher inventory differ")
    index = {(r["case"], r["id"]): i for i, r in enumerate(rows)}
    if len(index) != len(rows):
        raise ValueError("ambiguous question in publisher inventory")
    extra = supplement(graph, evidence)
    joined = [dict(r, linked=None, needs=extra[i]["needs"] if i in extra else [],
                   controlIndex=index.get((r["case"], r["control"])))
              for i, r in enumerate(rows)]
    for j, q in enumerate(graph["questions"]):
        if (q["case"], q["id"]) not in index:
            raise ValueError("missing published question for worker inputs")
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
        if row["controlIndex"] is None:
            raise ValueError("missing published control for worker inputs")
        control = joined[row["controlIndex"]]
        if (not row["needs"] or row["needs"] != control["needs"] or any(row[k] != control[k] for k in
                ("job", "observationsSha256", "reviewSha256"))):
            raise ValueError("question and control require different worker evidence")
    return joined


def trace(graph, joined, ordered, time_rows, *, projection=None):
    """Propagate forward, then invert independently to explain each affected question."""
    choice = graph["choices"][graph["selected"]]
    changed = choice["changed"]
    if projection is None:
        projection = path_graph.project(graph["nodes"], joined, ordered)
    _, check = projection.trial(changed)
    users = projection.consumers(changed)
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
    for i, (row, code) in enumerate(zip(joined, check["states"], strict=True)):
        state = STATES[code]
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
