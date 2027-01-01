"""Isolated CAM-04/CAM-05 stand-ins. Never inspect an ordinary landing to infer private acceptance."""
from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.refs import full_sha, key
from factory.rules import campaigns, campaign_dispatch as rules
from factory.rules.pair_dispatch import canonical, decode, require
from factory.services.campaigns import Campaigns

WRITER = itl.service("campaign-private-writer-fixture")


def record_id(actor, data, inputs):
    return key(["CAM-02 evidence", actor, data, inputs])


class Evidence:
    def __init__(self, dispatch):
        self.registry = Campaigns(dispatch.work)
        require(dispatch.verifier.rehearsal and dispatch.programs is None, "isolated evidence only")
        self.d, self.work = dispatch, dispatch.work

    def get(self, ref, kind, item=None):
        event = pairing.event(self.work, campaigns.digest(ref), "CampaignEvidence")
        data = event["data"]
        require(data["source"] == kind and (not item or data["item"] == item)
                and record_id(event["actor"], data, event["inputs"]) == ref, "different evidence or assignment")
        doc = decode(self.d.vault.read(data["document"]))
        require(doc["campaign"] == data["campaign"] and doc["item"] == data["item"] and doc["kind"] == kind,
                "evidence and document disagree")
        return event, doc

    def last(self, item, kind):
        row = next(self.work.events(kind="CampaignEvidence", work=item, source=kind, newest=True, limit=1), None)
        return row["event"]["id"] if row else None

    def submit(self, actor, work, kind, fields, inputs, snapshot):
        item = key(work)
        doc = dict(work, kind=kind, item=item, **fields)
        data = dict(campaign=work["campaign"], item=item, document=self.d.vault.save(canonical(doc)), source=kind)
        ref = record_id(actor, data, inputs)
        if not self.work.show(ref):
            self.work.apply(itl.record(ref, "CampaignEvidence", 1, "campaign/evidence/"+item, data,
                                       actor=actor, inputs=inputs), expect=snapshot, id=ref)
        return ref

    def reviewed(self, work, ref, *, positive):
        item = key(work)
        require(ref == self.last(item, "review"), "need the latest private review")
        event, review = self.get(ref, "review", item)
        handoff = self.last(item, "handoff")
        require(handoff and event["inputs"] == [handoff], "handoff changed after review")
        original, sent = self.get(handoff, "handoff", item)
        pair = rules.recipients(self.registry.inspect(work["campaign"]), work["team"])
        require(campaigns.owner(original["actor"]) == pair[0]["owner"]
                and campaigns.owner(event["actor"]) == pair[1]["owner"], "reviews require the assigned members")
        require(review["positive"] is positive and sent["revision"] == review["revision"]
                and all(sent[k] == review[k] == v for k, v in work.items()), "review does not match the assignment")
        return review

    def integrated(self, work, review):
        item = key(work)
        verdict = self.reviewed(work, review, positive=True)
        ref = self.last(item, "local-acceptance")
        require(ref, "waiting for private integration")
        record, local = self.get(ref, "local-acceptance", item)
        require(record["actor"] == WRITER and record["inputs"] == [review]
                and local["review"] == review and local["revision"] == verdict["revision"]
                and all(local[k] == v for k, v in work.items()), "different local integration receipt")
        campaigns.digest(local["checks"])
        require(not self.superseded(item, ref), "private acceptance superseded")
        return ref

    def superseded(self, item, ref):
        return any(row["event"]["inputs"] == [ref] for row in self.work.events(
            kind="CampaignEvidence", work=item, source="superseded"))

    def closed(self, item):
        return {campaigns.owner(row["event"]["actor"]) for row in self.work.events(
            kind="CampaignEvidence", work=item, source="closed")}

    def supply(self, campaign, item, kind, actor, **fields):
        """Simulate a report, private receipt or independent closure, never a real merge."""
        from factory.services.dispatch_campaign import CampaignDispatch
        from factory.services.campaign_receipts import connected
        require(kind == "finding" or not connected(self.work, campaign),
                "use the recorded campaign reports and private receipts")
        c = CampaignDispatch(self.d)
        view = self.registry.inspect(campaign)
        require(view["eligible"], "campaign inactive or held")
        work, _, _ = c.assignment(view, item, kind)
        pair = rules.recipients(view, work["team"])
        batch = c.started(item, pair)
        expected = {"handoff": {"revision"}, "review": {"handoff", "positive"},
                    "local-acceptance": {"review", "checks"}, "superseded": {"receipt", "supersededBy"},
                    "closed": {"review"}, "finding": {"area", "issue"}}
        require(kind in expected and fields.keys() == expected[kind], "wrong evidence fields")
        if kind in ("local-acceptance", "superseded"):
            require(actor == WRITER, "expected private writer fixture")
        else:
            member = next((s for s in pair if s["owner"] == campaigns.owner(actor)), None)
            require(member and member["owner"] not in self.closed(item), "not a current member")
        inputs = [batch]
        if kind == "handoff":
            require(member["role"] == "worker", "handoff requires the worker")
            require(full_sha(fields["revision"]) != work["base"], "empty handoff")
        elif kind == "review":
            handoff = fields["handoff"]
            require(member["role"] == "reviewer" and type(fields["positive"]) is bool
                    and handoff == self.last(item, "handoff"), "need the assigned reviewer and latest handoff")
            fields["revision"] = self.get(handoff, "handoff", item)[1]["revision"]
            inputs = [handoff]
        elif kind == "local-acceptance":
            verdict = self.reviewed(work, fields["review"], positive=True)
            campaigns.digest(fields["checks"])
            fields["revision"] = verdict["revision"]
            inputs = [fields["review"]]
        elif kind == "superseded":
            receipt = fields["receipt"]
            _, local = self.get(receipt, "local-acceptance", item)
            require(receipt == self.last(item, "local-acceptance")
                    and full_sha(fields["supersededBy"]) != local["revision"], "wrong replacement")
            inputs = [receipt]
        elif kind == "closed":
            inputs = [self.integrated(work, fields["review"])]
        elif kind == "finding":
            pairing.word(fields["area"], "area")
            require(fields["issue"] in ("missing", "mismatch"), "unsupported finding, ask the person")
        return self.submit(actor, work, kind, fields, inputs, view["snapshot"])
