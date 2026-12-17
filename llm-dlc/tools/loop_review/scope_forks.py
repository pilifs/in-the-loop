"""Explore question targets on one verified registration without reusing any candidate answers."""
import json

from .timing import representable, terms
from . import digest, encode, engine, native, paths, question_scope, scope_minimum, stall_fit, timing

SCHEMA = "factory-question-fork/v1"
CHECK_INTERVAL = 32


def _prepare(study):
    """Bind exact input classes to a checked baseline and a single broad policy."""
    if not native.library():
        return None
    rows, facts, classes = [], [], {}
    policy = study.original["policy"]

    if not all(map(representable, terms(policy))):
        return None
    for row in study.original["rows"]:
        if row["planGap"]:
            continue
        fact = row["evidence"]
        estimate, override = fact["estimate"], fact["explicit"]
        before, allowed = row["before"]["timeout"], row["after"]["timeout"] if row["open"] else None
        # Keep arbitrary precision, negative zero and legacy spellings on the
        # reference path. Never collapse two distinct input classes to f64.
        if any(v is not None and not representable(v) for v in (estimate, override, fact["ceiling"], before, allowed)):
            return None
        key = fact["purpose"], estimate
        rows.append((classes.setdefault(key, len(classes)), estimate, override, fact["ceiling"], before, allowed))
        facts.append(fact)
    index = native.Budget({"Budget": [terms(engine.DEFAULT), terms(policy), rows]})

    def selected(rule):
        if type(rule) is not question_scope.ExactRule or terms(rule.policy) != terms(policy):
            raise ValueError("budget selection differs from the indexed policy")
        ids = [classes[purpose, v] for purpose, values in rule.bands.items() for v in values]
        return [facts[i] for i in index.select(ids)]

    return selected


def _exposure(study, rule, selected=None):
    """Only requests changed by the broad proposal can survive a narrower estimate guard.

    Inspect every supported limit. Re-run the original time engine on the retained edits
    alone. This projection feeds the graph and stall checks and is never a time receipt.
    """
    if selected:
        jobs = selected(rule)
    else:
        jobs = []
        for row in study.original["rows"]:
            if row["planGap"]:
                continue
            fact = row["evidence"]
            terms = rule.terms(fact)
            before = row["before"]["timeout"]
            after = engine.limit(fact, terms)
            if float(after) == float(before):
                continue
            if terms is not rule.policy or not row["open"] or after != row["after"]["timeout"]:
                raise ValueError("guard would introduce a new worker request")
            jobs.append(fact)
    if not jobs:
        return dict(rows=[], summary=dict(open=0, crossings=0, crossingPasses=0, unexpected=0, violations=0))
    time = timing.review(dict(study.history, jobs=jobs), None, rule.policy)
    if time["summary"]["open"] != len(jobs) or time["summary"]["violations"]:
        raise ValueError("retained requests differ from their replay")
    return time


def _check(fork, full):
    """Compare the entire consequence graph projection, before producing a response."""
    expected = dict(full["choices"]["rule"], receipt=None)
    if (encode(fork["choices"]["rule"]) != encode(expected)
            or encode(fork["scope"]["proposal"]) != encode(full["scope"]["proposal"])
            or fork["scope"]["draftSha256"] != full["scope"]["draftSha256"]):
        raise RuntimeError("incremental fork differs from full replay")


class Trials:
    def __init__(self, comparison):
        study = self.study = comparison.study
        self.resolve = question_scope.selectors_for(study.start["questions"])
        self.clocks = stall_fit.clocks(study.original)
        self.index = question_scope.index(study.start, study.ordered, study.original, [])
        # Zero can compare equal with opposite signs. The full engine hashes
        # the signed float in the request, so keep that rare case on its path.
        self.full_only = any(row["before"].get("timeout") == 0 and
                             engine.request(row["evidence"], float(engine.limit(row["evidence"], engine.DEFAULT)))
                             != row["recordedRequest"] for row in study.original["rows"])
        self.selected = None if self.full_only else _prepare(study)
        self.jobs = {"job/" + row["id"]: row for row in study.original["rows"]}
        all_targets = range(len(study.start["questions"]))
        self.choices = question_scope.Choices(self.index)
        _, self.all_rules = self.choices.narrow(all_targets, study.original["policy"])
        # The signed registration already went through ordinary full replay.
        initial = comparison.target
        scope = initial["scope"]["proposal"]
        fork, _ = self.fork(scope["target"], scope.get("objective"))
        _check(fork, initial)
        self.count = 0

    def fork(self, target, objective):
        study = self.study
        if self.full_only:
            return study._compare(target, "rule", objective=objective, implementing=True)
        report = dict(study.start, selected="rule", scope=dict(self.index, target=target))
        scope = report["scope"]
        _, _, rule = question_scope.rules(scope, report["nodes"], study.ordered, study.original, objective,
                                         clocks=self.clocks, choices=self.choices)
        time = _exposure(study, rule, self.selected)
        choice = paths._choice(study.ordered, study.launches, study.original, time, None)
        if minimum := scope.get("minimum"):
            choice["protection"] = scope_minimum.protection(minimum, choice, time)
        report["choices"] = {"rule": choice}
        question_scope.bind(report, None)
        return report, rule

    def _unreachable(self, index):
        """Show the direct inputs under the broad policy, without inferring an upstream cause."""
        question = self.study.start["questions"][index]
        policy = self.study.original["policy"]
        inputs = {}
        for key in question["needs"]:
            if key not in self.jobs:
                inputs[key] = dict(kind=self.study.start["nodes"][key]["kind"])
                continue
            row = self.jobs[key]
            fact = row["evidence"]
            inputs[key] = dict(kind="job", purpose=row["purpose"], estimate=fact.get("estimate"),
                               explicit=fact.get("explicit"), ceiling=fact.get("ceiling"), gap=row["planGap"],
                               kept=row["purpose"] in policy["keep"] or row["id"] in policy["keepJobs"],
                               before=row["before"].get("timeout"), proposed=row["after"].get("timeout"))
        return dict(index=index, case=question["case"], id=question["id"], inputs=inputs)

    def request(self, data):
        if not isinstance(data, dict):
            raise ValueError("expected a question fork object")
        study = self.study
        questions = study.start["questions"]
        if set(data) == {"list"} and data["list"] is True:
            return dict(kind="questions", questions=[dict(index=i, case=q["case"], id=q["id"], verdict=q["verdict"],
                                                           state=self.index["baseline"][i])
                                                     for i, q in enumerate(questions)])
        if set(data) == {"tradeoffs"}:
            return dict(kind="tradeoffs", prices=question_scope.tradeoffs(study, data["tradeoffs"], choices=self.choices))
        objective = data.get("minimize")
        audit = data.get("audit", False)
        suggest = data.get("suggest", False)
        if type(suggest) is not bool or suggest and not objective:
            raise ValueError("suggest needs a minimum objective")
        if (set(data) - {"reopen", "target", "minimize", "audit", "suggest"} or type(audit) is not bool
                or ("reopen" in data) == ("target" in data)
                or objective is not None and objective not in scope_minimum.OBJECTIVES):
            raise ValueError("choose reopen or target, optionally minimize (questions or stalls) and audit (boolean)")
        if "reopen" in data:
            selectors = data["reopen"]
            if not isinstance(selectors, list) or not selectors or not all(isinstance(k, str) for k in selectors):
                raise ValueError("expected a nonempty list of question selectors")
            target = self.resolve(selectors)
        else:
            target = data["target"]
            if (not isinstance(target, list) or any(type(i) is not int or not 0 <= i < len(questions) for i in target)
                    or target != sorted(set(target))):
                raise ValueError("expected distinct, ascending linked question indices")
        fork, rule = self.fork(target, objective)
        self.count += 1
        pin = None
        if audit or self.count % CHECK_INTERVAL == 0:
            full, _ = study._compare(target, "rule", objective=objective, audit=True)
            _check(fork, full)
            pin = digest(encode(full))
        scope = fork["scope"]["proposal"]
        choice = fork["choices"]["rule"]
        delta = choice["scope"]
        exact = not (delta["missed"] or delta["unexpected"] or scope_minimum.failed(choice)
                     or choice["summary"]["unexpected"] or choice["summary"]["violations"])
        suggestion = None
        if suggest and not exact:
            suggestion = scope_minimum.expansion(fork["scope"], fork["nodes"], study.ordered, self.all_rules)
            if missing := suggestion.get("unreachable"):
                suggestion["firstUnreachable"] = self._unreachable(missing[0])
            if offered := suggestion.get("request"):
                alternative, _ = self.fork(offered["target"], objective)
                saved = alternative["scope"]["proposal"]
                if not saved["exact"] or saved["preview"]["jobs"] != suggestion["jobs"]:
                    raise RuntimeError("expanded target differs from forward replay")
                suggestion["scopeSha256"] = digest(encode(saved))
        return dict(kind="proposal", exact=exact, scope=scope, scopeSha256=digest(encode(scope)), suggestion=suggestion,
                    estimates=rule.bands, draftSha256=fork["scope"]["draftSha256"], fullReportSha256=pin,
                    choiceSha256=digest(encode(choice)), summary=choice["summary"], questions=delta,
                    protection=choice.get("protection"), changed=choice["changed"], shadowed=choice["shadowed"])


def serve(review, branch, source, output, *, compare_peer=None):
    """One local pipe, no external requests. A malformed request cannot edit the next fork."""
    trials = Trials(review.cases[0][1])
    study = trials.study
    s = review.summary
    parent = s["transcriptSha256"]
    planner = None

    def emit(i, result):
        output.write(encode(dict(result, schema=SCHEMA, parentSha256=parent, sequence=i)) + b"\n")
        output.flush()

    emit(0, dict(kind="ready", complete=s["complete"], checked=s["scope"], matched=s["ok"],
                 witness=s["fingerprint"], pinned=s["pinned"], filePinned=s["filePinned"], attempts=s["attempts"],
                 workerSha256=branch and branch["sha256"], workerStatus=branch and branch["packet"]["fact"]["status"],
                 historySha256=study.sha, evidenceSha256=study.start["evidenceSha256"],
                 jobs=study.original["summary"]["total"], plans=study.original["summary"]["plans"],
                 linked=len(study.start["questions"]), questions=study.start["questionsTotal"],
                 **({"measurementsMatched": branch["comparison"]["matched"]} if branch and "comparison" in branch else {}),
                 auditInterval=CHECK_INTERVAL))
    for i, line in enumerate(source, 1):
        try:
            data = json.loads(line)
            if isinstance(data, dict) and set(data) == {"review"}:
                item = data["review"]
                if compare_peer is None:
                    raise ValueError("select --attempt to compare signed reviews")
                if (not isinstance(item, dict) or set(item) != {"reference", "sha256", "attempt"} or not isinstance(item["reference"], str)
                        or not item["reference"].startswith('{"registration":')):
                    raise ValueError("supply an inline signed reference, journal sha256 and attempt")
                try:
                    pair = compare_peer(item["reference"].encode("ascii"), item["sha256"], item["attempt"])
                except (KeyError, TypeError, AttributeError, IndexError, OverflowError) as exc:
                    raise ValueError("invalid signed review") from exc
                result = dict(kind="reviewComparison", comparison=pair)
            elif isinstance(data, dict) and set(data) in ({"compare"}, {"pick"}):
                from . import precision
                if planner is None:
                    planner = precision.Planner(review)
                if "pick" in data:
                    result = planner.replay(data["pick"]).result()
                else:
                    result = planner.offers(data["compare"])
            else:
                result = trials.request(data)
        except (ValueError, RecursionError) as exc:
            result = dict(kind="refused", reason=str(exc))
        emit(i, result)
