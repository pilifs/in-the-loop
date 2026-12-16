"""Bring a worker discrepancy and the other matching receipts back into a source review."""
from collections import Counter
from functools import partial
import json

from . import audit_runner, bundle, call_case, digest, encode, engine, impact, proposal, rules, witness

FRAME = "factory-runner-repair/v1"


def _case(audit, policy):
    """Keep every supported prefix. A different job cannot stand in for a conflict."""
    rows = []
    for row in audit["rows"]:
        conflict = row["state"] == "conflict"
        if not conflict and row["state"] != "matched":
            continue
        if conflict:
            try:
                call_case.freeze(audit, row)
            except ValueError:
                raise ValueError(f"{row['id']} · resolve the conflict outside the rule calls first") from None
        fact = row["evidence"]
        receipt, = [s["sha256"] for s in fact["sources"] if s["path"].endswith("/result.json")]
        checks = [check for check in row["checks"] if "call" in check]
        # A wrong answer can mask a change of intent that would itself be out of scope.
        if fact["purpose"] not in policy["allow"] and "all" not in policy["allow"]:
            for check in checks:
                rule = check["call"][0]
                if ((rule == "budget" and check["expected"] != engine.limit(fact, engine.DEFAULT))
                        or (rule == "warning" and check["expected"] != rules.warn(fact["ratio"]))):
                    raise ValueError(f"{row['id']} · the declaration itself changes an unauthorized purpose")
        rows.append(dict(job=row["id"], conflict=conflict, reason=row["reason"], checks=checks,
                         receiptSha256=receipt, runnerCommit=fact["runnerCommit"], runnerDigest=fact["runnerDigest"]))
    if not audit["summary"]["conflict"]:
        raise ValueError("no conflicting rule call in this collection for the selected attempt")
    return dict(rows=rows, auditSha256=digest(encode(audit)),
                **{k: audit[k] for k in ("reviewSha256", "attempt", "programSha256", "collectionSha256",
                                         "revision", "summary")})


class Replay:
    """An independent cursor per attempt. Reuse only exact calls up to a change of request."""

    def __init__(self, case):
        self.case = case
        self.rows = [dict(r, checks=[dict(c, typedInput=encode(c["call"]).decode(), actual=None, matched=False)
                                     for c in r["checks"]]) for r in case["rows"]]

    def _ready(self, kind, *, recording=False):
        for row in self.rows:
            for check in row["checks"]:
                if check["call"][0] == kind:
                    yield check
                    # Step questions share a batch, but later calls on this
                    # job get no credit beyond the first different limit.
                    if recording and not check["matched"]:
                        break
                elif not check["matched"]:
                    break

    def questions(self, kind):
        for check in self._ready(kind):
            call = check["call"]
            yield call[1:] if kind == "step" else call

    def record(self, kind, answers):
        for check in self._ready(kind, recording=True):
            call = check["call"]
            value = answers[encode(call[1:] if kind == "step" else call)]
            ok = value == check["expected"]
            # On preserved calls the observed result is also the argument
            # the next round saw. Never borrow a float step for an int limit.
            if "reviewAnswer" in check:
                ok = ok and encode(value) == encode(check["reviewAnswer"])
            elif check["observed"] == check["expected"]:
                ok = ok and encode(value) == encode(check["observed"])
            check.update(actual=value, matched=ok)

    def result(self):
        for row in self.rows:
            if any(c["actual"] is None for c in row["checks"]):
                row["state"] = "open"
            elif any(not c["matched"] for c in row["checks"]):
                row["state"] = "failed"
            else:
                row["state"] = "fixed" if row["conflict"] else "preserved"
        counts = Counter(row["state"] for row in self.rows)
        return dict(self.case, rows=self.rows, fixed=counts["fixed"], preserved=counts["preserved"],
                    failed=counts["failed"] + counts["open"])


def regression(result):
    """Retain the audit inputs and receipt bindings, never the candidate answers or source."""
    if result["failed"] or not result["fixed"]:
        raise ValueError("unresolved receipt discrepancy")
    case = {k: v for k, v in result.items() if k not in ("rows", "diff", "fixed", "preserved", "failed")}
    case["rows"] = []
    for row in result["rows"]:
        inputs = {k: v for k, v in row.items() if k not in ("checks", "state")}
        inputs["checks"] = [{k: v for k, v in check.items() if k not in ("actual", "matched", "typedInput")}
                            for check in row["checks"]]
        case["rows"].append(inputs)
    return case


def compare_edit(compare, case, before, after, answer):
    report, replies = compare(answer, repair=Replay(case))
    report["repair"]["diff"] = "".join(line for key, name in proposal.NAMES.items()
                                        for line in proposal.diff("jobs/" + name, before[key].encode(), after[key].encode()))
    return report, replies


def original(plan):
    return json.loads(plan["parent"]["review"].partition("\n")[0])["body"]["event"]


def prepare(plan, *, publisher=None, openings=()):
    """Reproduce the old review and its audit before considering a new program."""
    if set(plan) != {"parent", "collection", "pin", "candidates"}:
        raise ValueError("unexpected repair registration")
    parent = plan["parent"]
    if set(parent) != {"review", "sha256", "attempt"} or type(parent["attempt"]) is not int:
        raise ValueError("expected a pinned source review and attempt")
    bundle._hex(parent["sha256"])
    n = parent["attempt"]
    summary, report, evidence = proposal.inspect(parent["review"].encode("ascii"), expected=parent["sha256"],
                                                selected=n, publisher=publisher, openings=openings, single=True)
    if not summary["ok"]:
        raise ValueError("start from a complete matching source review")
    audit = audit_runner.audit(plan["collection"], summary, report)
    bundle._check(audit["collectionSha256"], plan["pin"], "runner collection")
    case = _case(audit, report["policy"])
    candidates = plan["candidates"]
    if not isinstance(candidates, list) or not 1 <= len(candidates) <= witness.MAX_ATTEMPTS:
        raise ValueError(f"register between one and {witness.MAX_ATTEMPTS} candidates")
    old = original(plan)
    before = old["candidates"][n-1]["sources"]
    history = old["package"]["history"]
    compare = impact.prepare(history, report["historySha256"], old["intent"], history["inbox"])
    return [(c, partial(compare_edit, compare, case, before, c["sources"])) for c in candidates], evidence


def describe(result):
    counts = result["summary"]
    print("Parent review ·", result["reviewSha256"], "· attempt", result["attempt"])
    print("Collection SHA-256", result["collectionSha256"])
    print(f"Worker receipts · {counts['conflict']} conflicting · {counts['matched']} matching · "
          f"{counts['outside']} other versions · {counts['unknown']} unknown · {counts['sourceGaps']} source gaps")
    row = next(r for r in result["rows"] if r["conflict"])
    check = row["checks"][-1]
    actual = encode(check["actual"]).decode() if check["actual"] is not None else "withheld"
    print("First conflict ·", row["job"], "·", check["typedInput"])
    print(f"  Worker {encode(check['observed']).decode()} · expected {encode(check['expected']).decode()} · candidate {actual}")
    print("Only the rule calls were repeated. No new worker result is implied.")
