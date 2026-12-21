"""Compare two independently checked implementations at their actual calls and effects."""
from bisect import bisect_left

from . import digest, encode, implementation, native, rules

SCHEMA = "factory-review-comparison/v1"
BUCKETS = ("beforeOnly", "afterOnly", "changed", "representation", "unresolved")


class Capture:
    """Private evidence for one reader. Unconfirmed reports never enter the index."""

    def __init__(self, count):
        self.calls = {i: [] for i in range(1, count + 1)}
        self.questions = {}
        self.reports = {}

    def start(self, number, row, q):
        self.questions[row["questionsSha256"]] = q
        field = "steps" if row["kind"] == "step" else "calls"
        self.calls[number].append((q[field], None))

    def finish(self, number, row, answer):
        field = "steps" if row["kind"] == "step" else "calls"
        calls, _ = self.calls[number][-1]
        self.calls[number][-1] = calls, answer[field]


class Replay:
    """Bind the native index to one regenerated page and one exact selection."""

    def __init__(self, parent):
        self.comparison = parent.cases[0][1]
        self.questions = parent.traces.questions
        self.reports = parent.traces.reports
        paths = []
        for row in parent.summary["attempts"]:
            if row["status"] == "returned":
                exchanges = [(r["questionsSha256"], r["answersSha256"]) for r in row["rounds"]]
                paths.append((row["programSha256"], exchanges, row["reportSha256"]))
        self.index = native.Prepared({"Replay": paths})

    def project(self, attempt, ask):
        """Consume this journal's evidence exactly once. Resume full computation at a miss."""
        prefix = []
        answers = []
        while action := self.index.query({"NextCall": [attempt["programSha256"], answers]}):
            if "Complete" in action:
                pin = action["Complete"]
                report, paths_pin = self.reports[pin]
                return report, pin, paths_pin
            question = action["Ask"]
            answer = ask(self.questions[question])
            answers.append(attempt["rounds"][-1]["answersSha256"])
            prefix.append((question, answer))

        # These are the new witness's replies. Recompute from the start,
        # checking that the calls already consumed are exactly the prefix
        # generated from them. Never ask twice or borrow an earlier reply.
        consumed = iter(prefix)

        def supply(q):
            item = next(consumed, None)
            if item is None:
                return ask(q)
            if digest(encode(q)) != item[0]:
                raise ValueError("conditional replay changed a prior question")
            return item[1]

        report, pin, paths_pin = self.comparison.witnessed(supply)
        if next(consumed, None) is not None:
            raise ValueError("conditional replay skipped a prior question")
        return report, pin, paths_pin


def _counts(pairs):
    """Independent reference for the portable reader."""
    result = dict(identical=0, **{k: dict(count=0, first=None) for k in BUCKETS})
    for kind, i, j in pairs:
        if kind == "identical":
            result[kind] += 1
        else:
            bucket = result[kind]
            if not bucket["count"]:
                bucket["first"] = [i, j]
            bucket["count"] += 1
    return result


def _reference_calls(before, after):
    def index(batch):
        keys, answers = batch
        ids = {encode(k): i for i, k in enumerate(keys)}
        if (list(ids) != sorted(ids) or len(ids) != len(keys)
                or answers is not None and len(answers) != len(ids)):
            raise ValueError("inconsistent call inventory")
        return ids

    left, right = index(before), index(after)

    def pairs():
        for key in sorted(left.keys() | right.keys()):
            i, j = left.get(key), right.get(key)
            if i is None or j is None:
                kind = "afterOnly" if i is None else "beforeOnly"
            elif before[1] is None or after[1] is None:
                kind = "unresolved"
            else:
                a, b = before[1][i], after[1][j]
                if encode(a) == encode(b):
                    kind = "identical"
                elif type(a) is not bool and type(b) is not bool and rules.same_limit(a, b):
                    kind = "representation"
                else:
                    kind = "changed"
            yield kind, i, j

    return _counts(pairs())


def calls(before, after):
    """Inputs include generated probes. Do not infer absence from a missing start."""
    if before is None or after is None:
        return None
    diff = (native.query({"CompareCalls": [before, after]}) if native.library()
            else _reference_calls(before, after))
    for key in BUCKETS:
        if pair := diff[key]["first"]:
            i, j = pair
            args = before[0][i] if i is not None else after[0][j]
            diff[key]["first"] = dict(input=args, inputSha256=digest(encode(args)), positions=pair,
                                      before=None if i is None or before[1] is None else before[1][i],
                                      after=None if j is None or after[1] is None else after[1][j])
    return diff


def _column(a, b):
    def change(x, y):
        if x is None:
            return "unresolved" if y is None else "afterOnly"
        if y is None:
            return "beforeOnly"
        return "identical" if encode(x) == encode(y) else "changed"

    return _counts((change(x, y), i, i) for i, (x, y) in enumerate(zip(a, b, strict=True)))


def _columns(columns, locate):
    values = list(columns.values())
    counts = (native.query({"CompareColumns": values}) if native.library()
              else [_column(a, b) for a, b in values])
    result = {}
    for (key, (a, b)), diff in zip(columns.items(), counts, strict=True):
        del diff["representation"]
        for entry in diff.values():
            if isinstance(entry, dict) and entry["first"]:
                i, j = entry["first"]
                entry["first"] = dict(index=i, before=a[i], after=b[j], **locate(i, key))
        result[key] = diff
    return result


def _limit(row, peer):
    if "candidateRequest" not in row:
        return None
    result = dict(timeout=row["after"]["timeout"], open=row["open"])
    for step, other in zip(row["steps"], peer["steps"], strict=True):
        if not rules.same_limit(step["after"], other["after"]):
            result["firstStep"] = dict(index=step["index"], timeout=step["after"])
            break
    return result


def _request(before, after, i):
    """Resolve the first differing limit to both signed batches by typed key."""
    pair = before, after
    a, b = [side.report["rows"][i] for side in pair]
    result = dict(recorded=a.get("recordedRequest"), limits=[_limit(a, b), _limit(b, a)])
    if a.get("candidateRequest") == b.get("candidateRequest"):
        return result
    if not rules.same_limit(a["after"]["timeout"], b["after"]["timeout"]):
        kind, index = "budget", 0
        inputs = [implementation.budget_input(r["evidence"]) for r in (a, b)]
        values = [r["after"]["timeout"] for r in (a, b)]
    else:
        kind, index = "step", 1
        step = result["limits"][0]["firstStep"]["index"]
        spec = next(s for s in a["evidence"]["steps"] if s["index"] == step)
        inputs = [(r["after"]["timeout"], spec["explicit"]) for r in (a, b)]
        values = [limit["firstStep"]["timeout"] for limit in result["limits"]]
    positions = []
    for side, args, value in zip(pair, inputs, values, strict=True):
        calls, answers = side.traces.calls[side.summary["selected"]][index]
        key = encode(args)
        pos = bisect_left(calls, key, key=encode)
        if pos == len(calls) or encode(calls[pos]) != key or encode(answers[pos]) != encode(value):
            raise ValueError("changed request lacks its signed call")
        positions.append(pos)
    result["call"] = dict(kind=kind, inputs=inputs, positions=positions, answers=values)
    return result


def _jobs(before, after):
    rows = before.report["rows"], after.report["rows"]
    if any(a["id"] != b["id"] or a.get("recordedRequest") != b.get("recordedRequest")
           for a, b in zip(*rows, strict=True)):
        raise ValueError("worker baselines differ")

    def locate(i, key):
        info = dict(job=rows[0][i]["id"])
        if key == "requests":
            info.update(_request(before, after, i))
        return info

    columns = dict(requests=[[r.get("candidateRequest") for r in side] for side in rows],
                   warnings=[[r["after"].get("warning") for r in side] for side in rows],
                   flags=[[r.get("delivery", {}).get("after") for r in side] for side in rows])
    return dict(total=len(rows[0]), **_columns(columns, locate))


def _questions(before, after, study):
    choices = [side.report["paths"]["choices"]["rule"] for side in (before, after)]
    questions = study.start["questions"]
    states = [[None if s == "unknown" else s for s in c["states"]] for c in choices]
    if any(len(column) != len(questions) for column in states):
        raise ValueError("question inventories differ")

    def locate(i, _):
        q = questions[i]
        result = dict(case=q["case"], id=q["id"])
        for side, choice in zip(("beforeRoute", "afterRoute"), choices):
            if choice["states"][i] == "blocked":
                route, = study.ordered.routes(choice["changed"], [q])
                if not route:
                    raise ValueError("missing route from changed request")
                result[side] = route
                if route[0].startswith("job/"):
                    job = route[0][4:]
                    rows = before.report["rows"]
                    pos = bisect_left(rows, job, key=lambda r: r["id"])
                    if pos == len(rows) or rows[pos]["id"] != job:
                        raise ValueError("unknown worker on question route")
                    result["request"] = dict(job=job, index=pos, **_request(before, after, pos))
        return result

    total = study.start["questionsTotal"]
    return dict(total=total, unlinked=total - len(questions),
                **_columns(dict(support=states), locate))


def _side(review, number):
    summary = review.summary
    attempt = summary["attempts"][number - 1]
    info = {k: v for k, v in attempt.items() if k not in ("diff", "code")}
    return dict(journalSha256=summary["transcriptSha256"], witness=summary["fingerprint"],
                complete=summary["complete"], registered=len(summary["attempts"]), attempt=info,
                scopeSha256=review.evidence.get("scopeSha256"), accepted=summary["ok"])


def compare(before, after):
    """Compare only after each journal supplies its own authenticated evidence."""
    from . import proposal

    if any(type(side.summary["scope"]) is not int or side.traces is None for side in (before, after)):
        raise ValueError("select and trace one attempt on each side")
    if before.summary.get("combined") or after.summary.get("combined"):
        raise ValueError("a combined registration assigns different intents to individual programs")
    if before.summary.get("scoped") or after.summary.get("scoped"):
        if before.evidence.get("pageSha256") != after.evidence.get("pageSha256"):
            raise ValueError("signed reviews start from different pages")
    else:
        def context(review):
            return encode({k: v for k, v in review.plan.items() if k != "candidates"})
        if context(before) != context(after):
            raise ValueError("different review contexts")
    a, b = before.summary["selected"], after.summary["selected"]
    left, right = _side(before, a), _side(after, b)
    earlier, later = left["attempt"], right["attempt"]
    same_program = earlier["programSha256"] == later["programSha256"]
    same_scope = left["scopeSha256"] == right["scopeSha256"]
    rounds = {}
    for i, kind in enumerate(proposal.KINDS):
        pair = [(v[i] if i < len(v) else None) for v in (before.traces.calls[a], after.traces.calls[b])]
        rounds[kind] = calls(*pair)
    jobs = questions = same_report = None
    if before.report is not None and after.report is not None:
        same_report = earlier["reportSha256"] == later["reportSha256"]
        jobs = _jobs(before, after)
        if before.summary.get("scoped"):
            questions = _questions(before, after, before.cases[0][1].study)
    # The former attempt can be a counterexample. Both registrations must
    # close and the proposed implementation must pass its own full check.
    conflict = same_program and same_scope and same_report is False
    ok = left["complete"] and jobs is not None and right["accepted"] and not conflict
    return dict(schema=SCHEMA, before=left, after=right, pageSha256=before.evidence.get("pageSha256"),
                sameProgram=same_program, sameScope=same_scope, sameReport=same_report,
                rounds=rounds, jobs=jobs, questions=questions, conflict=conflict, ok=ok)


def describe(result):
    for side in ("before", "after"):
        view = result[side]
        row = view["attempt"]
        state = "complete" if view["complete"] else "INCOMPLETE"
        outcome = "matched" if view["accepted"] else "not accepted"
        print(f"{side.capitalize()} · attempt {row['number']} of {view['registered']} · {row['status']} · {state} · {outcome}")
        print("  Journal", view["journalSha256"])
        print("  Witness", view["witness"])
        print("  Program", row["programSha256"])
        if "reportSha256" in row:
            print(f"  {row['open']:,} outcomes open · {row['controls']} failed controls · "
                  f"{row['unexpected']} unexpected · {row['violations']} violations")
        if view["scopeSha256"]:
            print("  Selection", view["scopeSha256"])
    if not result["sameScope"]:
        print("Selections differ. Each implementation was checked against its own selection.")
    print("Calls include generated controls. Positions follow canonical input order.")
    for kind, diff in result["rounds"].items():
        if diff is None:
            print(f"{kind} · missing signed start")
            continue
        print(f"{kind} · {diff['identical']} identical · {diff['changed']['count']} changed · "
              f"{diff['representation']['count']} representation only · {diff['beforeOnly']['count']} before only · "
              f"{diff['afterOnly']['count']} after only · {diff['unresolved']['count']} unresolved")
        for k in ("changed", "representation"):
            if item := diff[k]["first"]:
                print(f"  First {k} · {encode(item['input']).decode()} · {item['before']} → {item['after']}")
    if jobs := result["jobs"]:
        changes = jobs["requests"]
        print(f"{changes['changed']['count']:,} changed worker requests on {jobs['total']:,} jobs · "
              f"{changes['unresolved']['count']:,} without request evidence")
        for name in ("warnings", "flags"):
            column = jobs[name]
            print(f"{name} · {column['changed']['count']:,} changed · {column['beforeOnly']['count']:,} lost · "
                  f"{column['afterOnly']['count']:,} gained · {column['unresolved']['count']:,} unresolved")
        if item := changes["changed"]["first"]:
            print("  First job ·", item["job"])
            _describe_call(item["call"])
    else:
        print("Missing a signed report. No worker or question comparison.")
    if questions := result["questions"]:
        diff = questions["support"]
        print(f"{diff['changed']['count']} changes of question support · "
              f"{diff['unresolved']['count']} unresolved on both sides · {questions['unlinked']} unlinked")
        if item := diff["changed"]["first"]:
            print(f"  {item['case']} · {item['id']} · {item['before']} → {item['after']}")
            print("  " + " → ".join(item.get("afterRoute") or item["beforeRoute"]))
            if "request" in item:
                _describe_call(item["request"]["call"])
    if result["conflict"]:
        print("Conflicting reports for the same program and selection.")
    print("Local witness observations only. No new worker result.")
    print("Comparison passed" if result["ok"] else "Comparison did not pass")


def _describe_call(call):
    print(f"  {call['kind']} positions {call['positions']} · {call['answers'][0]} → {call['answers'][1]} seconds")
