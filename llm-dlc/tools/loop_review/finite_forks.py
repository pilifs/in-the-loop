"""Choose worker changes on the expanded inventory. Every returned choice goes through full replay."""
import json

from . import bundle, control_focus, digest, encode, finite_paths, precision, path_graph, scope_minimum

PICK = "factory-finite-pick/v1"
PLAN = "factory-finite-pick/v2"
EVIDENCE = "factory-finite-pick/v3"
FULL = (PICK, PLAN, EVIDENCE)
PRIORITIES = ("questions", "outcomes", "separate", "evidence")
PIPE = "factory-finite-fork/v1"


class Menu:
    """Every choice binds its full affected set, including questions outside the earlier JVM inventory."""

    def __init__(self, planner, joined, primary=()):
        self.planner = planner
        self.joined = joined
        self.primary = primary
        primary_for = {i: j for j, item in enumerate(primary) for i in item["indices"]}
        self.group_ids, self.hits, self.lost = {}, {}, {}
        study = planner.study
        self.projection = path_graph.project(study.start["nodes"], joined, study.ordered)
        users = self.projection.consumers(study.start["choices"]["original"]["changed"])
        self.primary_for = primary_for
        self.users = users
        self.finite = {i for i, row in enumerate(joined) if not row.get("gap")}
        # All members of a group move together. Index a group once, even
        # when hundreds of targets or more than one grouping select it.
        groups, seen, options = [], {}, {}
        # Re-evaluate all proposals in parallel, including the supplemental
        # measurement paths. Check the reverse index on this inventory too.
        alternatives = [jobs for allowed in planner.groups.values() for jobs in allowed.jobs.values()]
        impacts = iter(study.ordered.sweep(alternatives, joined))
        for by, allowed in planner.groups.items():
            candidates = [[] for _ in joined]
            self.group_ids[by], self.hits[by], self.lost[by] = {}, {}, {}
            for index, jobs in allowed.jobs.items():
                reached = set(next(impacts))
                if reached != {i for job in jobs for i in users[job]}:
                    raise ValueError("worker sweep differs from reverse dependency index")
                old = {joined[i]["linked"] for i in reached if joined[i]["linked"] is not None}
                if old != allowed.hits[index]:
                    raise ValueError("budget group differs from the original worker paths")
                if not reached:
                    continue
                ordered = tuple(key[4:] for key in sorted(jobs, key=allowed.order.__getitem__))
                if ordered not in seen:
                    seen[ordered] = len(groups)
                    groups.append(dict(jobs=list(ordered), reached=sorted(reached)))
                # The page shares equal groups across groupings. Use the planner’s
                # original per-grouping indices for reproducible ties.
                self.group_ids[by][seen[ordered]] = index
                self.hits[by][index] = reached
                self.lost[by][index] = {primary_for[i] for i in reached if i in primary_for}
                rank = len(reached), len(jobs), index, seen[ordered]
                for i in reached:
                    candidates[i].append(rank)
            options[by] = [[rank[-1] for rank in sorted(group)] for group in candidates]
        self.header = dict(schema=PICK, parentSha256=planner.parent, linksSha256=finite_paths.LINKS,
                           inventorySha256=control_focus.INVENTORY)
        self.data = dict(header=self.header, groups=groups, options=options)

    def _options(self, i, by, keep):
        if type(i) is not int or not 0 <= i < len(self.joined) or by not in precision.OPTIONS:
            raise ValueError("choose a publisher index and a budget grouping")
        if (not isinstance(keep, list) or i in keep
                or any(type(j) is not int or not 0 <= j < len(self.joined) or not self.joined[j]["needs"] for j in keep)
                or keep != sorted(set(keep))):
            raise ValueError("keep must list other worker paths once each in ascending order")
        fixed = set(keep)
        return [g for g in self.data["options"][by][i] if fixed.isdisjoint(self.data["groups"][g]["reached"])]

    def _pick(self, i, by, keep, groups):
        if not groups:
            return None
        return dict(self.header, question=i, by=by, keep=keep, **self.data["groups"][groups[0]])

    def probe(self, jobs):
        """Project the proposed direct requests together, without activating any setup changes."""
        groups = self.planner.groups["job"]
        allowed = {k for keys in groups.jobs.values() for k in keys if k[4:] in jobs}
        if not allowed:
            return None
        keys = sorted(allowed, key=groups.order.__getitem__)
        reached = sorted({i for key in keys for i in self.users[key]})
        pick = dict(self.header, schema="factory-measurement-probe/v1", jobs=[k[4:] for k in keys],
                    reached=reached, keep=[])
        return self._project(pick)

    def _loss(self, by, choices, assume):
        """A direct reading can offset one cause only. Any other cause still blocks its question.

        Each request belongs to one group, so the union of these losses
        also accounts for setup changes in another selected group.
        """
        if (not isinstance(assume, list) or any(type(i) is not int or i not in self.finite for i in assume)
                or assume != sorted(set(assume))):
            raise ValueError("expected ordered finite indices for the evidence assumptions")
        direct = {i: "job/" + self.joined[i]["job"] for i in assume}
        unanswered = {}
        missing = {}
        for g in choices:
            jobs = self.planner.groups[by].jobs[g]
            unresolved = self.hits[by][g] & self.finite
            for i, job in direct.items():
                if job in jobs and all(i not in self.users[k] for k in jobs if k != job):
                    unresolved.discard(i)
            unanswered[g] = unresolved
            missing[g] = {self.primary_for[i] for i in unresolved if i in self.primary_for}
        return unanswered, missing

    def plans(self, targets, by, keep, *, assume=None, support=None):
        """Rank on full effects by default. Assumptions affect ranking only, never a verdict."""
        if (not isinstance(targets, list) or not targets or by not in precision.OPTIONS
                or any(type(i) is not int or not 0 <= i < len(self.joined) for i in targets)
                or targets != sorted(set(targets))):
            raise ValueError("choose distinct ascending publisher indices and a grouping")
        # Reuse the single-target constraints. Omit groups reaching no target or any protected question.
        available = {i: self._options(i, by, keep) for i in targets}
        missing = [i for i, groups in available.items() if not groups]
        if missing:
            return dict(unreachable=missing)
        group_id = self.group_ids[by]
        relevant = {group_id[g] for groups in available.values() for g in groups}
        separate = sorted({group_id[groups[0]] for groups in available.values()})
        wanted = set(targets)
        hit, lost = self.hits[by], self.lost[by]
        choices = {i: hit[i] & wanted for i in relevant}
        extra = {i: hit[i] - wanted for i in relevant}
        allowed = self.planner.groups[by]

        def plan(indices, priority):
            jobs = sorted((k for i in indices for k in allowed.jobs[i]), key=allowed.order.__getitem__)
            return dict(self.header, schema=PLAN, targets=targets, by=by, keep=keep, priority=priority,
                        groups=list(indices), jobs=[k[4:] for k in jobs],
                        reached=sorted(set().union(*(hit[i] for i in indices))),
                        affectedPrimary=sorted(set().union(*(lost[i] for i in indices))))

        plans = dict(questions=plan(scope_minimum.cover(choices, allowed.weights, extra=extra), "questions"),
                     outcomes=plan(scope_minimum.cover(choices, allowed.weights, extra=extra, outcomes=lost), "outcomes"),
                     separate=plan(separate, "separate"))
        if assume is not None:
            unanswered, missing = self._loss(by, choices, assume)
            best = scope_minimum.cover(choices, allowed.weights, extra=unanswered, outcomes=missing, reach=hit)
            plans["evidence"] = dict(plan(best, "evidence"), schema=EVIDENCE, assume=assume)
            if support is not None:
                for key, proposal in plans.items():
                    groups = proposal["groups"]
                    pending = set().union(*(unanswered[g] for g in groups))
                    support[key] = dict(unanswered=sorted(pending),
                                        missingPrimary=sorted(set().union(*(missing[g] for g in groups))),
                                        recovered=sorted(self.finite.intersection(proposal["reached"]) - pending))
        return plans

    def replay(self, pick, *, alternatives=None, assume=None, support=None):
        by, keep = pick["by"], pick["keep"]
        if pick.get("schema") in (PLAN, EVIDENCE):
            # The branch command checks the conditional choice alone. The consequences
            # reader independently checks its assumptions against verified experiments.
            if pick["schema"] == EVIDENCE and assume is None:
                assume = pick["assume"]
                if not isinstance(assume, list):
                    raise ValueError("missing evidence assumptions")
            plans = self.plans(pick["targets"], by, keep, assume=assume, support=support)
            if alternatives is not None:
                alternatives.update(plans)
            expected = plans.get(pick["priority"])
        else:
            i = pick["question"]
            expected = self._pick(i, by, keep, self._options(i, by, keep))
        bundle._check(pick, expected, "full budget choice")
        return self._project(expected)

    def _project(self, expected):
        accepted = sorted(self.joined[i]["linked"] for i in expected["reached"]
                          if self.joined[i]["linked"] is not None)
        return self.planner.project(expected, accepted)

    def offers(self, i, keep):
        choices, required = {}, {}
        for by in precision.OPTIONS:
            groups = self._options(i, by, keep)
            choices[by] = self._pick(i, by, keep, groups)
            if groups:
                hits = (self.hits[by][self.group_ids[by][g]] for g in groups)
                required[by] = sorted(set.intersection(*hits) - {i})
        row = self.joined[i]
        return dict(kind="choices", question=i, case=row["case"], id=row["id"], linked=row["linked"],
                    hasPath=bool(row["needs"]), options=choices, unavoidable=required)


def routes(study, rows):
    """One shortest explanation for each blocked question. Keep every cause in the comparison."""
    sources = {"job/" + job for r in rows for job in r["causes"]}
    indices = [i for i, row in enumerate(rows) if row["causes"]]
    found = study.ordered.routes(sources, [rows[i] for i in indices])
    if not all(found):
        raise ValueError("missing explanation for blocked question")
    return {str(i): path for i, path in zip(indices, found, strict=True)}


def _checked(review, data):
    if (set(data) - {"pick", "scope", "match"} or type(data.get("match", False)) is not bool
            or any(not isinstance(data[k], dict) for k in ("pick", "scope") if k in data)):
        raise ValueError("provide a question index or a budget pick with optional scope or match flag")
    report = review.compare(**data)
    views = {k: dict(counts=v["counts"], assessed=v["assessed"]) for k, v in report["views"].items()}
    final = report["views"].get("combined", report["views"]["both"])
    changed = [dict(index=i, case=r["case"], id=r["id"], before=r["verdict"], after=final["verdicts"][i],
                    state=final["states"][i], causes=r["causes"]) for i, r in enumerate(report["rows"])
               if r["causes"] or final["states"][i] in ("intended", "unexpected")]
    return dict(kind="checked", reportSha256=digest(encode(report)), worker=report["worker"],
                expansion=report["expansion"], observation=report["observation"], views=views, affected=changed,
                routes=report.get("routes"), **{k: report[k] for k in ("matches", "plans", "support") if k in report},
                inScope=not (report["worker"]["additional"] or report["publisher"]["focus"]["additional"]))


def serve(review, source, output):
    """The local caller supplies only JSON values. The session accepts no paths or source code."""
    def emit(n, result):
        output.write(encode(dict(result, schema=PIPE, sequence=n)) + b"\n")
        output.flush()

    inventory = [dict(case=r["case"], id=r["id"], linked=r["linked"], hasPath=bool(r["needs"]), gap=r["gap"])
                 for r in review.joined]
    emit(0, dict(kind="ready", parentSha256=review.planner.parent, inventorySha256=control_focus.INVENTORY,
                 linksSha256=finite_paths.LINKS, publisher=review.publisher, questions=inventory,
                 experiments=list(review.experiments.imports)))
    for n, line in enumerate(source, 1):
        try:
            data = json.loads(line)
            if not isinstance(data, dict):
                raise ValueError("expected a fork object")
            if set(data) in ({"question"}, {"question", "keep"}):
                result = review.menu.offers(data["question"], data.get("keep", []))
            elif {"questions", "by"} <= data.keys() <= {"questions", "by", "keep", "match"}:
                if type(data.get("match", False)) is not bool:
                    raise ValueError("match must be a boolean")
                support = {}
                assume = review.assumptions() if data.get("match") else None
                plans = review.menu.plans(data["questions"], data["by"], data.get("keep", []),
                                          assume=assume, support=support)
                result = dict(kind="plans", **plans, **(dict(support=support) if support else {}))
            else:
                result = _checked(review, data)
        except (ValueError, KeyError, TypeError, RecursionError, OverflowError) as exc:
            result = dict(kind="refused", reason=str(exc))
        emit(n, result)
