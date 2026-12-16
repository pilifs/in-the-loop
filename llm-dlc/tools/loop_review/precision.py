"""Compare how precisely three kinds of budget edits can isolate linked questions."""
from collections import defaultdict
from dataclasses import dataclass
import json
import sys

from . import digest, encode, files, path_graph, paths, question_scope, scope_minimum, stall_fit

SCHEMA = "factory-budget-pick/v1"
OPTIONS = ("estimate", "prepared", "job")


class Groups:
    """Disjoint request groups. Every member moves, even one with no known consumers."""

    def __init__(self, groups, users, forbidden, order):
        self.jobs, self.hits, self.weights = {}, {}, {}
        self.providers = defaultdict(list)
        self.order = order
        for i, (_, jobs) in enumerate(sorted(groups.items())):
            if not forbidden.isdisjoint(jobs):
                continue
            self.jobs[i] = jobs
            self.weights[i] = len(jobs)
            self.hits[i] = {q for key in jobs for q in users[key]}
            for q in self.hits[i]:
                self.providers[q].append(i)

    def offer(self, target):
        need = set(target)
        if missing := need - self.providers.keys():
            return dict(unreachable=sorted(missing))
        relevant = {i for q in need for i in self.providers[q]}
        choices = {i: self.hits[i] & need for i in relevant}
        extra = {i: self.hits[i] - need for i in relevant}
        chosen = scope_minimum.cover(choices, self.weights, extra=extra)
        jobs = sorted((k for i in chosen for k in self.jobs[i]), key=self.order.__getitem__)
        return dict(added=sorted(set().union(*(extra[i] for i in chosen))), jobs=[k[4:] for k in jobs])


class Planner:
    """A verified parent fixes the time proposal, original declarations and dependency graph."""

    def __init__(self, review):
        if not review.summary.get("scoped") or not review.summary["complete"]:
            raise ValueError("budget choices require a complete question journal")
        self.parent = review.summary["transcriptSha256"]
        self.check = dict(scope=review.summary["scope"], matched=review.summary["ok"])
        comparison = review.cases[0][1]
        self.study = study = comparison.study
        start = study.start
        if start["branch"] is not None:
            raise ValueError("compare budget choices separately from a launch fork")
        self.questions = start["questions"]
        self.scope = scope = comparison.target["scope"]
        nodes = start["nodes"]
        gates = review.plan["page"]["inputs"]["gates"]
        order = {key: i for i, key in enumerate(study.ordered)}
        _, _, exposed, _ = stall_fit.clocks(study.original)
        self.passes = ["job/" + key for key in exposed]
        _, forbidden = path_graph.required(nodes, study.ordered, [dict(needs=self.passes)])
        forbidden.update(scope["surprises"])
        groups = {name: defaultdict(list) for name in OPTIONS}
        self.jobs = {}
        changed = start["choices"]["original"]["changed"]
        for group in scope["groups"]:
            budget = group["purpose"], group["estimate"]
            forbidden.update(group["protected"])
            for key in group["jobs"] + group["protected"]:
                node = nodes[key]
                job = key[4:]
                # Both fields come from the job declaration. Neither the bundle returned
                # later nor the outcome of a superseded attempt can split a group.
                keys = tuple(t["key"] for t in node["inputs"])
                replacement = gates[job]["supersedes"] is not None
                groups["estimate"][budget].append(key)
                if keys:
                    groups["prepared"][(*budget, keys, replacement)].append(key)
                groups["job"][key].append(key)
                if key in changed:
                    self.jobs[job] = dict(purpose=node["purpose"], estimate=node["estimate"], keys=keys,
                                          replacement=replacement, before=node["before"], after=changed[key]["after"],
                                          status=node["status"], wall=node["wall"], users=scope["users"][key])
        self.groups = {name: Groups(g, scope["users"], forbidden, order) for name, g in groups.items()}

    def validate(self, target):
        if (not isinstance(target, list) or not target
                or any(type(i) is not int or not 0 <= i < len(self.questions) for i in target)
                or target != sorted(set(target))):
            raise ValueError("choose one or more distinct ascending linked question indices")

    def compare(self, target):
        self.validate(target)
        return dict(target=target, **{name: groups.offer(target) for name, groups in self.groups.items()})

    def offers(self, target):
        row = self.compare(target)
        options = {}
        for name in OPTIONS:
            offer = row[name]
            if "jobs" in offer:
                offer = dict(schema=SCHEMA, parentSha256=self.parent, by=name, target=target, **offer)
            options[name] = offer
        return dict(kind="comparison", target=target, options=options)

    def survey(self):
        cases = defaultdict(list)
        questions = []
        for i, q in enumerate(self.questions):
            cases[q["case"]].append(i)
            questions.append(dict(case=q["case"], id=q["id"], statement=q["statement"], verdict=q["verdict"],
                                  state=self.scope["baseline"][i], **self.compare([i])))
        summary = self.study.original["summary"]
        return dict(parentSha256=self.parent, parentCheck=self.check, revision=self.study.start["revision"],
                    jobsTotal=summary["total"], plans=summary["plans"], questionsTotal=self.study.start["questionsTotal"],
                    protectedPasses=len(self.passes), questions=questions, jobs=self.jobs,
                    preparedJobs=sum(bool(r["keys"]) for r in self.jobs.values()),
                    unlinked=sum(not r["users"] for r in self.jobs.values()),
                    cases=[dict(case=case, **self.compare(indices)) for case, indices in cases.items()])

    def replay(self, pick):
        """Re-solve the target. Project only the selected changes and check every forward path."""
        if not isinstance(pick, dict) or set(pick) != {"schema", "parentSha256", "target", "by", "jobs", "added"}:
            raise ValueError("expected a complete budget pick")
        target, by = pick["target"], pick["by"]
        self.validate(target)
        if by not in OPTIONS:
            raise ValueError("unknown budget grouping")
        offer = self.groups[by].offer(target)
        expected = dict(schema=SCHEMA, parentSha256=self.parent, by=by, target=target, **offer)
        if "unreachable" in offer or encode(expected) != encode(pick):
            raise ValueError("budget selection differs from the minimum on this journal")
        return self.project(pick, sorted(target + offer["added"]))

    def project(self, pick, accepted):
        """Replay a solved selection. Its caller verifies the minimum on its own question inventory."""
        study = self.study
        original = study.original
        policy = original["policy"]
        keep = set(policy["keepJobs"]).union(self.jobs.keys() - pick["jobs"])
        time = files.review(study.history, study.sha, dict(policy, keepJobs=sorted(keep)), original)
        choice = paths._choice(study.start, study.ordered, {}, original, time, files.receipt(time))
        preview = question_scope.classify(choice, accepted)
        protection = dict(passes=self.passes, failures=[])
        choice["protection"] = scope_minimum.protection(protection, choice, time)
        if (preview["blocked"] != accepted or scope_minimum.failed(choice)
                or choice["summary"]["violations"] or choice["summary"]["unexpected"]
                or set(choice["changed"]) != {"job/" + job for job in pick["jobs"]}
                or any(encode(change) != encode(study.start["choices"]["original"]["changed"][key])
                       for key, change in choice["changed"].items())):
            raise ValueError("budget choice differs from full time or dependency replay")
        report = dict(study.start, schema="factory-budget-paths/v1", pick=pick, selected="picked",
                      choices=dict(original=study.start["choices"]["original"], picked=choice))
        return Selection(report, time, self.scope["users"], digest(encode(report)))


@dataclass(frozen=True)
class Selection:
    paths: dict
    time: dict
    users: dict
    sha: str

    def result(self):
        choice = self.paths["choices"]["picked"]
        return dict(kind="checked", pick=self.paths["pick"], reportSha256=self.sha, summary=choice["summary"],
                    protection=choice["protection"], changed=choice["changed"], shadowed=choice["shadowed"],
                    timeSha256=choice["receipt"]["reportSha256"])


def totals(rows):
    return {by: dict(exact=sum(row[by].get("added") == [] for row in rows),
                     expand=sum(bool(row[by].get("added")) for row in rows),
                     unreachable=sum("unreachable" in row[by] for row in rows)) for by in OPTIONS}


def run(args, review):
    planner = Planner(review)
    summary = review.summary
    if not args.json:
        print("Parent journal ·", planner.parent, "·", "matched" if summary["ok"] else "implementation mismatch")
        print("Unsigned budget choices on the original proposal · New worker outcomes stay separate")
    if args.map:
        from . import precision_page
        survey = planner.survey()
        page = precision_page.render(survey).encode()
        files.put(args.map, page)
        if args.json:
            sys.stdout.buffer.write(encode(survey) + b"\n")
        else:
            print(f"{survey['plans']}/{survey['jobsTotal']} budgets assessed · {len(survey['questions'])}/"
                  f"{survey['questionsTotal']} linked questions · {survey['protectedPasses']} exposed passes protected")
            for kind in ("cases", "questions"):
                for by, counts in totals(survey[kind]).items():
                    print(f"{kind} · {by} · {counts['exact']} alone · {counts['expand']} need more · "
                          f"{counts['unreachable']} unreachable")
            print("Private planner · SHA-256", digest(page))
        return False

    selection = planner.replay(json.loads(args.pick.read_bytes()))
    if args.expect_pick is not None and selection.sha != args.expect_pick:
        raise ValueError("budget report differs from the supplied digest")
    report = selection.paths
    observation = None
    if args.branch:
        from . import bundle, prepared_test
        bundle._hex(args.branch[1])
        packet, sha = files.read(*args.branch)
        if digest(encode(packet)) != sha:
            raise ValueError("noncanonical worker observation")
        target = prepared_test.Target(review, selection)
        comparison = prepared_test.verify(packet, target, expected_replay=args.expect_replay)
        observation = dict(packet=packet, sha256=sha, comparison=comparison,
                           questions=target.users["job/" + packet["original"]])
    if args.html:
        from . import paths_page
        html = paths_page.render(report, selection.sha, parent_check=planner.check, observation=observation)
        files.put(args.html, html.encode())
    if args.json:
        sys.stdout.buffer.write(encode(dict(report=report, reportSha256=selection.sha, observation=observation)) + b"\n")
    else:
        pick = report["pick"]
        print(f"{pick['by']} · {len(pick['target'])} requested · {len(pick['added'])} additional linked questions")
        print("First changed request ·", pick["jobs"][0])
        paths.describe(report, selection.sha)
        if observation:
            prepared_test.describe(packet, source=False, comparison=comparison)
    return bool(observation and prepared_test.failed(packet, comparison))
