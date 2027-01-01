"""Prefer later attempts under explicit file requirements. No worker runs."""
from collections import Counter
from dataclasses import asdict
from itertools import zip_longest
import json

from itl import Claim, History, Node, Output
from review_order import digest, encode, normalized, revision

FILES = ("counts", "finite", "open", "rows", "literal", "execution")


def project(execution, job, facts):
    """Read the original bytes again before deriving any file comparisons."""
    if digest(execution) != facts["executionSha256"]:
        raise ValueError("execution differs from its recorded digest")
    def distinct(items):
        fields = dict(items)
        if len(fields) != len(items):
            raise ValueError("ambiguous duplicate field in execution")
        return fields
    run = json.loads(execution, object_pairs_hook=distinct)
    if run["job"] != job:
        raise ValueError("execution belongs to another job")
    rows = normalized(run)
    if digest(encode(rows)) != facts["rowsSha256"]:
        raise ValueError("normalized rows differ from the timing assessment")
    return dict(execution=execution, literal=encode(run["rows"]), rows=encode(rows),
                counts=encode(Counter(r["kind"] for r in rows)),
                finite=encode([r for r in rows if r["kind"] == "finite"]),
                open=encode([r for r in rows if r["kind"] == "open"]))


def history(parent, source, executions, *, binary="itl"):
    """Build a private inventory over the original attempts and citation links."""
    if source.get("fileRule") != "itl-review-files/v1" or parent.revision != revision(source):
        raise ValueError("file evidence differs from the selected projection")
    nodes = [n for n in parent.nodes.values() if n.id not in parent.choices]
    outputs, claims = [], list(parent.claims.values())
    projected = {}
    for key, choice in parent.choices.items():
        eligible = [k for k, rank in choice.candidates if type(rank) is int]
        for job in eligible:
            if job not in executions:
                raise ValueError("missing execution for " + job)
            projected[job] = project(executions[job].encode(), job, source["facts"][job])
            for name, raw in projected[job].items():
                nodes.append(Node(name + "/" + job, [job], kind="artifact",
                                  basis="itl-review-files/v1/" + name, sha256=digest(raw)))
        for name in FILES:
            output = name + "/" + key
            outputs.append(Output(output, key, {k: name + "/" + k for k in eligible}))
            claims.append(Claim(output, [output], verdict="file consumer"))
    if projected.keys() != executions.keys():
        raise ValueError("unexpected execution outside the selected inventory")
    branch = History(nodes, claims, choices=parent.choices.values(), outputs=outputs,
                     revision=parent.pin, binary=binary)
    return branch, projected


def prefer(h, position="last", *, require=(), withhold=()):
    """Prioritize by report position, after eligibility and file checks."""
    if position not in ("last", "second") or isinstance(require, str):
        raise ValueError("expected a report priority and a list of file names")
    required = tuple(require)
    if not set(required) <= set(FILES):
        raise ValueError("unknown file requirement")
    ranks = {}
    for key, choice in h.choices.items():
        jobs = [k for k, rank in choice.candidates if type(rank) is int]
        # Second tries exactly the next eligible entry, falling back to
        # the first. Last scans backwards for the last qualifying match.
        priority = jobs[1:2] + jobs[:1] + jobs[2:] if position == "second" else reversed(jobs)
        ranks[key] = {job: rank for rank, job in enumerate(priority)}
    return h.reselect("earliest", ranks=ranks, withhold=withhold,
                      require_match=[name + "/" + key for key in h.choices for name in required])


def difference(a, b):
    """First difference in ordered rows, indexed from one for the display."""
    for pos, (old, new) in enumerate(zip_longest(json.loads(a), json.loads(b)), 1):
        if encode(old) == encode(new):
            continue
        left, right = old or {}, new or {}
        fields = sorted(k for k in left.keys() | right.keys()
                        if k not in left or k not in right or encode(left[k]) != encode(right[k]))
        def describe(row):
            if row is None:
                return "absent"
            labels = [str(row[k]) for k in ("kind", "claim", "side") if k in row]
            if "outcome" in fields and "outcome" in row:
                value = encode(row["outcome"]).decode()
                labels.append(value if len(value) <= 120 else value[:119] + "…")
            return " · ".join(labels)
        return dict(row=pos, fields=fields, previous=describe(old), proposed=describe(new))


def cases(h, projected, result):
    rows = {}
    for key, decision in result.decisions.items():
        files = {name: result.outputs[name + "/" + key].status for name in FILES}
        previous, proposed = decision.previous, decision.proposed
        excluded = {job: [k.split("/", 1)[0] for k in reasons]
                    for job, reasons in result.excluded.get(key, {}).items()}
        eligible = sum(type(rank) is int for _, rank in h.choices[key].candidates)
        row = dict(**asdict(decision), files=files, excluded=excluded, eligible=eligible)
        if previous and proposed:
            a, b = projected[previous], projected[proposed]
            for name in FILES:
                expected = "same" if previous == proposed else "matched" if a[name] == b[name] else "different"
                if files[name] != expected:
                    raise ValueError("file comparison differs from direct observation")
            row.update(first=difference(a["rows"], b["rows"]), counts=[json.loads(f["counts"]) for f in (a, b)])
        rows[key] = row
    return rows


def compare(parent, source, executions, *, withhold=(), binary="itl"):
    """Check every displayed scenario against the original evidence."""
    withheld = tuple(withhold)
    if any(k not in parent.nodes or parent.nodes[k].kind != "attempt" for k in withheld):
        raise ValueError("withhold an attempt from the selected cohort")
    h, projected = history(parent, source, executions, binary=binary)
    policies = {}
    with h:
        for position in ("last", "second"):
            for rule in ("any", *FILES):
                result = prefer(h, position, require=[] if rule == "any" else [rule], withhold=withheld)
                raw = result.receipt()
                h.check(raw, expected=result.question)
                policies[position + "/" + rule] = dict(cases=cases(h, projected, result), selection=json.loads(raw))
    return dict(schema=source["fileRule"], parent=parent.pin, inventory=h.pin, policies=policies)
