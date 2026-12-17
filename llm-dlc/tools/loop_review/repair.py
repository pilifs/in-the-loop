"""Bring a worker discrepancy and the other matching receipts back into a source review."""
from collections import Counter
from functools import partial
import json

from . import audit_runner, bundle, call_case, digest, encode, engine, impact, implementation, proposal, rules, witness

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
        receipt = _receipt(fact)
        if not receipt:
            raise ValueError("expected one receipt per audited job")
        checks = [check for check in row["checks"] if "call" in check]
        # A wrong answer can mask a change of intent that would itself be out of scope.
        if fact["purpose"] not in policy["allow"] and "all" not in policy["allow"]:
            for check in checks:
                rule = check["call"][0]
                if ((rule == "budget" and not rules.same_limit(check["expected"], engine.limit(fact, engine.DEFAULT)))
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
            ok = implementation.agrees(kind, check["expected"], value)
            # On preserved calls the observed result is also the argument
            # the next round saw. Never borrow a float step for an int limit.
            if "reviewAnswer" in check:
                ok = ok and encode(value) == encode(check["reviewAnswer"])
            elif implementation.agrees(kind, check["expected"], check["observed"]):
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
    old = proposal.verify(parent["review"].encode("ascii"), expected=parent["sha256"], selected=n,
                          publisher=publisher, openings=openings, single=True)
    if not old.summary["ok"]:
        raise ValueError("start from a complete matching source review")
    audit = audit_runner.audit(plan["collection"], old.summary, old.report)
    bundle._check(audit["collectionSha256"], plan["pin"], "runner collection")
    case = _case(audit, old.report["policy"])
    candidates = plan["candidates"]
    if not isinstance(candidates, list) or not 1 <= len(candidates) <= witness.MAX_ATTEMPTS:
        raise ValueError(f"register between one and {witness.MAX_ATTEMPTS} candidates")
    # Only reuse the checked inputs, never the parent's answers or witness.
    previous, compare = old.cases[n - 1]
    before = previous["sources"]
    return [(c, partial(compare_edit, compare, case, before, c["sources"])) for c in candidates], old.evidence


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


def _receipt(fact):
    refs = [s["sha256"] for s in fact.get("sources", ()) if s["path"].endswith("/result.json")]
    if len(refs) == 1:
        bundle._hex(refs[0])
        return refs[0]


def _retained(prior, before, now):
    """Day indexes grow as results arrive. The job, receipt, runner inventory and facts must stay fixed."""
    def evidence(fact, version, detail):
        key = {k: v for k, v in fact.items() if k != "sources"}
        sources = [s for s in fact["sources"] if not s["path"].endswith("/index.json")]
        return encode([key, sources, version, detail])

    if not now:
        return False
    original = evidence(before, prior["versions"].get(before["runnerCommit"]), prior["evidence"].get(before["id"]))
    return original == evidence(now["evidence"], now["version"], now["detail"])


def followup(checked, prior, audit, *, local):
    """Join new observations to distinct repaired calls. A worker result never transfers to the old job."""
    bundle._check(digest(encode(prior)), checked["collectionSha256"], "audited collection")
    earlier = {f["id"]: f for f in prior["history"]["jobs"]}
    by_id = {r["id"]: r for r in audit["rows"]}
    used = set(filter(None, map(_receipt, earlier.values())))
    copies = Counter(_receipt(r["evidence"]) for r in by_id.values())
    groups, missing = {}, []
    for row in checked["rows"]:
        key = row["job"]
        fact, now = earlier[key], by_id.get(key)
        if not _retained(prior, fact, now):
            missing.append(key)
        if row["conflict"]:
            call = row["checks"][-1]
            group = groups.setdefault(call["typedInput"], dict(typedInput=call["typedInput"], original=[],
                                                              expected=encode(call["actual"]).decode(), matches=[]))
            group["original"].append(key)
    added = 0
    for key, row in by_id.items():
        if key in earlier:
            continue
        added += 1
        if row["state"] != "matched":
            continue
        fact = row["evidence"]
        receipt = _receipt(fact)
        if not receipt or receipt in used or copies[receipt] != 1:
            continue
        for check in row["checks"]:
            if "call" not in check:
                continue
            group = groups.get(encode(check["call"]).decode())
            if group and encode(check["observed"]).decode() == group["expected"]:
                group["matches"].append(dict(job=key, receiptSha256=receipt, decision=check["decision"],
                                             runnerCommit=fact["runnerCommit"], runnerDigest=fact["runnerDigest"],
                                             status=fact["status"]))
    observed = sum(bool(g["matches"]) for g in groups.values())
    counts = audit["summary"]
    ok = (0 < observed == len(groups) and not missing and not counts["conflict"] and not counts["sourceGaps"])
    return dict(groups=list(groups.values()), observed=observed, ok=ok, prior=len(checked["rows"]),
                retained=len(checked["rows"]) - len(missing), missing=missing, added=added,
                sourceChecked=local, auditSha256=digest(encode(audit)),
                **{k: audit[k] for k in ("attempt", "revision", "collectionSha256", "summary")})


def describe_followup(result):
    print(f"Distinct repaired inputs · {result['observed']} of {len(result['groups'])} observed on new jobs · "
          f"{result['retained']} of {result['prior']} earlier checked receipts retained")
    if result["missing"]:
        print("First missing or changed receipt ·", result["missing"][0])
    for g in result["groups"]:
        first = g["matches"][0]["job"] if g["matches"] else "OPEN"
        print(f"  {g['typedInput']} → {g['expected']} · {len(g['original'])} original conflicts · {first}")
    print("Matches concern rule calls only. Original job outcomes stay open.")
