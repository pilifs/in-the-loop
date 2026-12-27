"""Follow an assignment through individual review, combination, the frozen return and its disposition."""
from collections import defaultdict

from engine.python import itl_work as itl
from factory.base.refs import key
from factory.rules import campaign_branches, campaign_integration as rules, campaign_queue, campaigns
from .audit import exact, require


def short(value):
    return value.rsplit("/", 1)[-1]


class Integration:
    def __init__(self, ledger):
        self.ledger, self.bounds = ledger, ledger.bounds
        self.audit, self.expect = ledger.audit, ledger.expect
        self.last, self.reviewers, self.reviews = {}, {}, {}
        self.steps, self.freezes, self.verdicts = {}, {}, {}
        self.attempts, self.acceptances = {}, {}
        self.last_trial = {}
        self.included = defaultdict(dict)

    def suite(self, row, part, revision, tasks):
        doc = row.get("doc", row["data"])
        suite = doc[part] if part else doc
        named = suite["named"]
        result = rules.result(named)
        require(suite["revision"] == revision and result == suite["result"])
        proof = self.bounds.checks(row, part, suite)
        if "whole" in named:
            covers = sorted(short(t) for t in tasks if named.get(short(t)) in ("passed", "failed"))
            self.expect("check", owner=row["data"]["campaign"], revision=revision, check="whole", result=result,
                        covers=covers, missing=None if proof else "check-output")
        return result

    def check(self, row, user):
        store = self.ledger
        i, d, doc = row["id"], row["data"], row["doc"]
        name, action = d["campaign"], d["action"]
        view = store.active[name]
        paused = view["state"] == "paused"
        # A pause records a new head. It can preserve a decision about the
        # prior cut, but cannot authorize a new submission.
        underlying = store.seen[view["head"]]["data"]["previous"] if paused else view["head"]
        branch = store.branch_ids[name]
        if action == "advance":
            branch = store.seen[branch]["data"]["previous"]
        require(d["membership"] == view["head"] and d["branch"] == branch and d["document"] == key(doc))
        inputs = sorted([branch, view["head"]] + ([self.last[name]] if name in self.last else []))
        require(i == key(["CampaignIntegration", user, d, inputs]))
        self.bounds.inputs(row, inputs)
        self.last[name] = i
        if action in ("trial", "advance", "freeze"):
            require(campaigns.owner(user) == view["manager"] and not view["holds"]
                    and not doc["control"]["paused"] and not doc["control"]["stopped"])
        if action == "start":
            require(name not in self.reviewers)
            reviewer = self.reviewers[name] = doc["reviewer"]
            require(user == campaigns.DISPATCHER and reviewer != view["manager"]
                    and reviewer not in {m["owner"] for m in view["members"]})
            check = doc["checks"]
            require(check["revision"] == view["base"] and rules.result(check["named"]) == check["result"] == "passed")
            self.bounds.checks(row, "checks", check)
        elif action == "review":
            work = store.works[doc["item"]]
            require(work["campaign"] == name and exact(doc["work"], work))
            current = campaign_queue.inspect(store.queues[name], view)["tasks"][work["task"]]
            reports = {}
            for role in ("worker", "reviewer"):
                member = doc["reports"][role]["member"]
                require(store.members[member] == work and store.seen[member]["data"]["role"] == role)
                report = store.progress[member]
                r = report["data"]
                require(r.get("report") and report["doc"]["text"])
                reports[role] = dict(member=member, report=report["id"], owner=report["actor"]["owner"],
                    seq=report["seq"], **{k: r[k] for k in ("phase", "revision", "base", "state")},
                    **{k: work[k] for k in ("team", "round", "generation")})
            require(campaigns.owner(user) == reports["reviewer"]["owner"] and type(doc["positive"]) is bool)
            verified = rules.contribution(view, current, reports)
            require(all(exact(doc[k], v) for k, v in verified.items()))
            self.reviews[doc["item"]] = i
            common = dict(owner=name, revision=verified["revision"], task=short(work["task"]), base=work["base"])
            self.expect("review", **common, verdict="yes" if doc["positive"] else "no")
            if doc["positive"]:
                self.expect("task", **common, state="reviewed", pair=work["team"])
        elif action == "trial":
            self.trial(row, name, doc)
            self.last_trial[name, branch, doc["review"]] = i
        elif action == "advance":
            self.advance(row, name, doc)
        elif action == "freeze":
            require(view["state"] == "consolidating" and not view["outstanding"] and store.queues[name]["finished"]
                    and doc["base"] == store.branches[name]["mainline"] and bool(doc["members"])
                    and doc["candidate"] == store.branches[name]["head"] and doc["queue"] == store.queue_ids[name]
                    and doc["required"] == store.commission[name] and doc["members"] == self.included[name])
            if name in self.freezes:
                require(self.attempts.get(self.freezes[name]) in rules.SETTLED)
            require({"whole", *map(short, doc["required"])} <= doc["checks"]["named"].keys())
            require(self.suite(row, "checks", doc["candidate"], doc["members"]) == "passed")
            self.freezes[name] = i
            self.expect("freeze", owner=name, revision=doc["candidate"], base=doc["base"])
        elif action == "verdict":
            rules.reviewer(view, self.reviewers[name], user)
            target = store.seen[doc["subject"]]
            fields = target["data"]
            checked = target["doc"]
            require(type(doc["positive"]) is bool and target["kind"] == "CampaignIntegration"
                    and fields["action"] in ("trial", "freeze") and checked.get("operation") != "child"
                    and checked["checks"]["result"] == "passed" and checked["control"] == doc["control"]
                    and fields["membership"] == underlying and all(d[k] == fields[k] for k in ("branch", "campaign")))
            self.verdicts[doc["subject"]] = row
            self.expect("review", owner=name, revision=checked["candidate"], base=checked.get("base") or checked["line"],
                        verdict="yes" if doc["positive"] else "no")
        elif action == "writer":
            require(user == itl.service("campaign-return-fixture"))
            frozen = doc["subject"]
            require(frozen == self.freezes[name])
            subject = store.seen[frozen]
            result = doc["result"]
            phase = view["previousState"] if paused else view["state"]
            require(phase == "consolidating")
            if paused and result in ("unknown", "accepted"):
                require(result == "accepted" and self.attempts.get(frozen) == "unknown")
            rules.answer(self.attempts.get(frozen), result)
            self.attempts[frozen] = result
            source = subject["doc"]
            if result in ("unknown", "accepted"):
                review = self.verdicts.get(frozen)
                require(review and review["doc"]["positive"] is True and review["seq"] < row["seq"])
                require(review["doc"]["control"] == source["control"] == doc["control"]
                        and review["data"]["membership"] == subject["data"]["membership"] == underlying
                        and subject["data"]["branch"] == branch
                        and source["candidate"] == store.branches[name]["head"]
                        and source["queue"] == store.queue_ids[name] and source["members"] == self.included[name]
                        and not view["holds"] and name not in self.acceptances)
            if result == "accepted":
                combined = rules.combined(store.cuts[underlying], dict(source, id=frozen), dict(review["doc"], id=review["id"]))
                self.acceptances[name] = combined
                self.bounds.admission(row, combined)
            else:
                self.bounds.disposition(row)
            self.expect("submit", owner=name, id=frozen, candidate=source["candidate"], base=source["base"],
                        result=result, contains=sorted(v["revision"] for v in source["members"].values()),
                        why="the writer says so" if result == "refused" else None,
                        missing=None if i in self.bounds.confirmed else "writer-receipt")
        elif action == "reopen":
            require(user == campaigns.DISPATCHER and doc["freeze"] == self.freezes[name]
                    and self.attempts[doc["freeze"]] in rules.SETTLED)
            trial = store.seen[doc["trial"]]["doc"]
            require(trial["result"] in rules.FAILED and doc["task"] in trial["affected"])
            self.included[name].pop(doc["task"])
            self.expect("campaign", owner=name, state="active", by="dispatcher", repair=short(doc["task"]),
                        submission=doc["freeze"], trial=trial["candidate"])
        else:
            self.audit.missing("unverified-integration-action")

    def trial(self, row, name, doc):
        store = self.ledger
        require(doc["before"] == store.branches[name]["head"] and doc["members"] == self.included[name]
                and doc["queue"] == store.queue_ids[name] and doc["operation"] in ("child", "line", "repair"))
        tasks = list(doc["members"])
        review = doc["review"]
        require(bool(review) == (doc["operation"] != "line"))
        if review:
            original = store.seen[review]["doc"]
            require(original["positive"] is True and original["revision"] == doc["source"]
                    and review == self.reviews[original["item"]] and original["work"]["campaign"] == name)
            tasks.append(original["work"]["task"])
        else:
            require(doc["source"] == doc["line"])
        if doc.get("individual"):
            if review:
                self.suite(row, "individual", doc["source"], tasks[-1:])
            else:
                suite = doc["individual"]
                require(suite["result"] == rules.result(suite["named"]) and suite["revision"] == doc["source"])
                self.bounds.checks(row, "individual", suite)
        if doc.get("checks"):
            self.suite(row, "checks", doc["candidate"], tasks)
        outcomes = [doc[k]["result"] for k in ("individual", "checks") if doc.get(k) and doc[k]["result"] != "passed"]
        result = outcomes[-1] if outcomes else "passed" if doc.get("checks") else "conflict"
        require(result == doc["result"])
        if result != "passed":
            affected = list(map(short, doc["affected"]))
            affected = affected[0] if len(affected) == 1 else affected or None
            if result == "conflict":
                self.expect("conflict", owner=name, revision=doc["source"], head=doc["before"], affected=affected)
            self.expect("head", owner=name, before=doc["before"], after=doc.get("candidate"), result="refused",
                        mainline=doc["line"] if doc["operation"] != "child" else None,
                        adds=[doc["source"]] if review else [], affected=affected, why=f"the trial is {result}")

    def advance(self, row, name, doc):
        store = self.ledger
        trial = store.seen[doc["trial"]]
        tested = trial["doc"]
        branch = store.seen[store.branch_ids[name]]["data"]
        store.unconfirmed_heads.remove(store.branch_ids[name])
        require(trial["data"]["action"] == "trial" and trial["data"]["campaign"] == name
                and trial["data"]["branch"] == branch["previous"]
                and trial["data"]["membership"] == store.active[name]["head"]
                and self.last_trial[name, branch["previous"], tested["review"]] == trial["id"]
                and tested["control"] == doc["control"] and tested["queue"] == store.queue_ids[name]
                and tested["members"] == self.included[name]
                and tested["result"] == "passed" and tested["candidate"] == doc["after"] == branch["head"]
                and tested["before"] == doc["before"] and tested["checks"] == doc["checks"]
                and doc["members"] == store.active[name]["members"] and key(doc["accepted"]) == branch["evidence"])
        local = doc["local"]
        require(bool(local) == bool(tested["review"]) and (key(local) if local else None) == doc["receipt"])
        if local:
            review = store.seen[tested["review"]]["doc"]
            expected = {k: v for k, v in review["work"].items() if k != "item"}
            require(exact(local, dict(expected, kind="local-acceptance", checks=key(tested["checks"]),
                                      review=tested["review"], revision=review["revision"])))
            self.included[name][local["task"]] = local
        if tested["operation"] == "child":
            require(exact(doc["accepted"], local))
        else:
            vote = self.verdicts[doc["trial"]]
            view = store.active[name]
            accepted = dict({k: view[k] for k in campaign_branches.SCOPE}, kind="mainline-acceptance",
                            membership=view["head"], expectedHead=doc["before"], mainline=tested["line"],
                            revision=doc["after"], checks=key(tested["checks"]), review=vote["id"])
            require(vote["doc"]["positive"] is True and exact(doc["accepted"], accepted))
        step = dict(owner=name, before=doc["before"], after=doc["after"], adds=[tested["source"]] if local else [])
        self.steps[name] = row["id"], step, tested, local
        self.expect("step", id=row["id"], **step)

    def observation(self, row):
        data, kind = row["data"], row["kind"]
        name = data.get("campaign")
        if kind == "Ref":
            observed = self.bounds.ref(row)
            advance = self.steps.pop(name, None)
            if advance:
                ident, step, trial, local = advance
                require(data["head"] == step["after"] and data["before"] == step["before"])
                self.expect("head", **step, step=ident, result="advanced", contains=data["contains"], edits=data["edits"],
                            mainline=trial["line"] if trial["operation"] != "child" else None,
                            missing=None if observed else "git-evidence")
                if local:
                    self.expect("task", state="on branch", owner=name, pair=local["team"], task=short(local["task"]),
                                missing=None if observed else "git-evidence")
            else:
                self.expect("head", owner=name, before=data["before"], after=data["head"], adds=[], result="advanced",
                            contains=data["contains"], edits=data["edits"], missing=None if observed else "git-evidence")
        elif kind == "Line":
            self.expect("line", **data, missing=None if self.bounds.line(row) else "line-evidence")
        elif kind == "Ran":
            self.suite(row, None, data["revision"], [t for t in data["named"] if t != "whole"])
        else:
            self.expect("tried", owner=name, by=data["by"], why=data["why"], would=data["would"],
                        missing="refusal-observation")

    def end(self):
        if self.steps:
            self.audit.missing("unobserved-branch")
        if "unknown" in self.attempts.values():
            self.audit.missing("unresolved-writer-attempt")
        if not set(self.freezes.values()) <= self.attempts.keys():
            self.audit.missing("undisposed-freeze")
