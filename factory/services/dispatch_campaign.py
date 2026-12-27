"""Independent campaign permissions. The production dispatcher does not import this module."""
from __future__ import annotations

from engine.python import itl_work as itl
from factory.base import pairing
from factory.base.refs import key
from factory.rules import campaign_dispatch as rules
from factory.rules.pair_dispatch import canonical, require
from . import dispatch_permission as ordinary
from .campaigns import Campaigns
from .pair_dispatch import still_current

OPERATOR = itl.service("campaign-trial-operator")
PREFIX = "campaign/dispatch/v1/"


def permission_slot(campaign):
    return PREFIX + pairing.word(campaign, "campaign") + "/grant"


class Permissions:
    def __init__(self, dispatch):
        self.campaigns = Campaigns(dispatch.work)  # Requires the exact disposable Journal.
        require(dispatch.verifier.rehearsal and dispatch.programs is None,
                "campaign messaging requires the isolated rehearsal without client programs")
        self.d, self.work = dispatch, dispatch.work

    def prepare(self, campaign, objective, work, *, until, limits=None):
        """Return unsigned canonical bytes. The signer is held by the separate operator fixture."""
        view = self.campaigns.inspect(campaign)
        return self.prepare_at(view, dict(objective=objective, work=work, start=int(self.d.clock()),
                                          until=until, limits=rules.MAXIMUM if limits is None else limits))

    def cancellation(self, campaign, grant):
        return canonical(dict(format=rules.FORMAT, action="revoke", namespace=self.d.scope,
                              campaign=pairing.word(campaign), grant=grant))

    def commit(self, raw, signature):
        """Activate or revoke only the exact selection signed by the trial operator."""
        doc = self.d.verifier.verify(raw, signature)
        require(doc.get("format") == rules.FORMAT and doc.get("namespace") == self.d.scope,
                "not a permission for this campaign rehearsal")
        action = doc["action"]
        require(action in ("approve", "revoke"), "unknown permission action")
        campaign = doc["commission"]["campaign"] if action == "approve" else doc["campaign"]
        marker = permission_slot(campaign)
        ref = key([PREFIX, doc])
        if self.work.show(ref):
            return ref  # Never reselect an old permission on retry.
        if action == "approve":
            view = self.campaigns.inspect(campaign)
            cut, prior = view["snapshot"], view["head"]
            require(self.prepare_at(view, doc) == raw, "campaign or selection changed since signing")
            require(doc["start"] <= self.d.clock() < doc["until"], "campaign permission expired")
            value, generation = ref, doc["sequence"]-1
        else:
            cut = self.work.ask({"status": {}})["head"]
            prior, generation = self.work.value(marker)
            require(prior and raw == self.cancellation(campaign, prior), "revoke the exact current grant")
            value = None
        data = dict(campaign=campaign, action=action, document=self.d.vault.save(raw),
                    proof=self.d.vault.save(signature))
        self.work.apply(itl.record(ref, "CampaignPermission", 1, marker, data, actor=OPERATOR, inputs=[prior]),
                        itl.put(marker, value, generation), expect=cut, id=ref)
        return ref

    def prepare_at(self, view, doc):
        origin = ordinary.origin(self.d)[0]
        prior, generation = self.work.value(permission_slot(view["campaign"]))
        require(not prior, "revoke the existing campaign grant first")
        return canonical(rules.permission(view, origin, self.d.scope, generation+1, doc["objective"],
                                          doc["work"], doc["limits"], doc["start"], doc["until"]))

    def signed(self, ref):
        event = pairing.event(self.work, ref, "CampaignPermission")
        data = event["data"]
        grant = self.d.verifier.verify(self.d.vault.read(data["document"]), self.d.vault.read(data["proof"]))
        require(grant.get("format") == rules.FORMAT and grant["namespace"] == self.d.scope
                and event["actor"] == OPERATOR and grant["action"] == data["action"] == "approve"
                and data["campaign"] == grant["commission"]["campaign"]
                and ref == key([PREFIX, grant]) and event["inputs"] == [grant["membership"]],
                "invalid campaign approval")
        return grant

    def current(self, campaign, ref):
        g = self.signed(ref)
        view = self.campaigns.inspect(campaign)
        require(self.work.value(permission_slot(campaign)) == (ref, g["sequence"])
                and g["commission"] == rules.identity(view) and view["eligible"],
                "campaign permission revoked, stopped or ownership changed")
        require(g["start"] <= self.d.clock() < g["until"], "campaign permission expired")
        origin, advisor, _ = ordinary.origin(self.d)
        still_current(origin, g["origin"])
        return g, view, advisor
