"""An invented packet. No manager, session, approval, journal, sender or writer is contacted."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from factory import campaign_pilot as pilot
from factory.base.refs import encoded, key
from factory.rules import campaign_admission as writer, campaign_integration, campaign_queue

AT = 1798380000


def commit(name):
    return key(["invented commit", name])[:40]


def example():
    """Make owner projections on paper. None is an authenticated decision."""
    m = pilot.document(pilot.SOURCE)
    teams = ["Dune", "Fog"]
    members = []
    for team in teams:
        for role in ("worker", "reviewer"):
            seat = f"{team}-{role}"
            members.append(dict(team=team, seat=seat, role=role, workspace=seat, folder=key(["folder", seat]),
                                owner=key(["owner", seat]), assignment=key(["previous", seat])))
    p = dict(campaign="labels", parent="Q8101", edition=2, frozen=key("invented parent page"), base=commit("base"),
             manager=key("invented manager"), members=members)
    ref = dict(receipt=key("selection"), id="campaign/labels", edition=2, sha256=p["frozen"], scope="campaign",
               generation=3, queues=["Q8101"], coverage={"whole": "Q8101"}, binding=key("desk decision"))
    required = {"labels/task/text": key(["check", "plain"]), "labels/task/data": key(["check", "json"])}
    permission = dict(receipt=key("grant"), sequence=4, start=AT-120, until=AT+300, limits=m["limits"])
    subject = dict(proposal=p, selection=ref, contact="mica", readiness=key("intake evidence"), membership=key("membership"),
                   run=key("trial"), producer=key("lab"), bundle=key("invented bundle"), ordinaryPair=[key("rain-W"), key("rain-R")],
                   journal=key("one journal"), backup=key("cold boundary"),
                   assignments=dict(zip(required, teams)), required=required, permission=permission, tenure=2,
                   stopGeneration=7, stopAt=AT+600, privateHead=commit("head"), changedBase=commit("ordinary"))
    claim = key(["campaign/labels", 2, p["frozen"], "mica", subject["readiness"]])
    checks = dict(whole="passed", plain="passed", json="passed")
    local = {task: dict(kind="local-acceptance", task=task, team=team, revision=commit(task),
                        review=key(["review", task]), checks=key(["checks", task])) for task, team in subject["assignments"].items()}
    frozen = dict(id=key("new freeze"), base=subject["changedBase"], candidate=subject["privateHead"],
                  checks=dict(revision=subject["privateHead"], named=checks, result="passed"), required=required, members=local, exceptions=[])
    view = dict(p, version=1, generation=2, head=subject["membership"])
    doc = campaign_integration.combined(view, frozen, dict(subject=frozen["id"], positive=True, id=key("whole review")))
    sent = writer.attempt(doc)
    receipt = dict(state="accepted", before=sent["expectedBase"], after=sent["revision"], candidate=sent["revision"],
                   attempt=key(sent), submission=sent["submission"], evidence=dict(integrity=dict(errors=0), campaignReturn=doc))
    people = [member["owner"] for member in members]
    software = ["operator", "sender", p["manager"], *people, *subject["ordinaryPair"]]
    subject["software"] = {name: key(["installed fixture", name]) for name in [*software, "itl"]}
    facts = {
        "registry": dict(enrolled=True, stoppedWrites=0, rollbackTested=True, journal=subject["journal"]),
        "selection": dict(ref, status="accepted", use="allocate", assignment="mica", claim=claim),
        "routes": dict(reference=key(ref), manager=p["manager"], claim=claim, charter=key([m["objective"], required])),
        "protection": dict(protected=["dispatch", "workspace", "writer"], membership=subject["membership"]),
        "ordinary": dict(settled=teams, parallel=subject["ordinaryPair"], duringCampaign=True),
        "grant": dict(format="pairs.dispatch.campaign/1", slot=permission, limits=permission["limits"], manager=p["manager"], membership=subject["membership"],
                      stopGeneration=7, tenure=2, revoked=False),
        "software": dict(bundles=dict.fromkeys(software, subject["bundle"]), software=subject["software"], oldClientRefused=True),
        "delivery": dict(reads={person: key(["start", person]) for person in people}, reconciled=True),
        "review": dict(reviews={task: dict(worker=key(["handoff", task]), reviewer=key(["report", task]), acceptance=key(entry))
                                for task, entry in local.items()}, secondStart=True),
        "outcomes": dict(editionDigest=p["frozen"], required=required, commission=campaign_queue.commission(p, required)),
        "pause": dict(fenced=["pause", "hold", "stop", "revocation", "expiry"], freshChecks=True),
        "correction": dict(base=subject["changedBase"], task="labels/task/text", team="Dune", prior="refused",
                           review=local["labels/task/text"]["review"]),
        "exclusion": dict(privateLandings=0, ordinaryPassed=True),
        "combined": dict(sent=sent, reply="unknown", landings=[sent["submission"]], onLine=True, byParent=receipt, bySubmission=receipt),
        "release": dict(released=teams, pending=[], ordinaryAgain=teams),
        "rehearsal": dict(standIns=[], gaps=[], producer=subject["producer"], demonstrates=True, scenarios=dict.fromkeys(m["scenarios"], "shown")),
        "independent": dict(verifier=key("independent reader")),
        "capture": dict(currentManifest=True, custody=True, redaction=True, withdrawals=True),
        "suite": dict(named=checks, omitted=[], slowDecision="authorized and passed", decisionRecord=key("invented suite decision")),
        "preview": dict(effectiveUntil=AT+300, stopped=False),
    }
    head = subject["privateHead"]
    facts["isolation"] = dict(preservedHead=head, reserved=teams, ordinarySyncExcluded=True)
    facts["retention"] = dict(preservedHead=head, reserved=teams, trialRefs=True, survived=["cleanup", "pause", "abandonment"])
    facts["restore"] = dict(preservedHead=head, backup=subject["backup"], journal=subject["journal"], cold=True, vault=True,
                            ledger=True, permissions=True, queue=True, uncertainWriterReconciled=True)
    packet = dict(format="campaign-packet/1", kind="synthetic", pin=m["pin"],
                  objective=key([m["objective"], m["tasks"], m["parallel"]]), subject=subject, results={})
    rows = {}
    scope = key([key(m), subject])
    for name, spec in m["checks"].items():
        component = spec["component"]
        rows[name] = json.loads(encoded(dict(format="campaign-result/1", kind="synthetic", check=name, pin=m["pin"],
            component=component, build=m["components"][component]["build"], status="passed", observed=AT-1, validUntil=AT+1000,
            receipt=key(["fixture", name]), subject=scope, facts=facts[name])))
    rows["independent"]["facts"]["rechecked"] = key(rows["rehearsal"])
    return packet, rows


def supply(folder, packet, rows):
    for name, row in rows.items():
        file = name + ".json"
        (folder / file).write_text(encoded(row))
        packet["results"][name] = dict(file=file, sha256=key(row))
    path = folder / "packet.json"
    path.write_text(encoded(packet))
    return path


class Pilot(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def inspect(self, packet, rows, at=AT):
        packet["results"] = {name: dict(file=name, sha256=key(row)) for name, row in rows.items()}
        def load(ref):
            return pilot.decode(encoded(rows[ref["file"]]).encode(), ref["sha256"])
        result = pilot.assess(pilot.document(pilot.SOURCE), packet, at, load)
        self.assertIs(result["activation"], False)
        return " ".join(result["blockers"])

    # guards: esc-1985af9b18b14b2395d8fcd2f5eeabd2
    def test_existing_sequence_is_incomplete_and_a_synthetic_pass_is_only_a_comparison(self):
        result = pilot.check(pilot.PACKAGE / "incomplete.json", AT)
        self.assertFalse(result["activation"])
        self.assertIn("4 stand-ins", result["blockers"][-1])
        self.assertIn("Q112 version missing", result["blockers"][-1])
        self.assertTrue(any("Q119/selection" in issue for issue in result["blockers"]))
        packet, rows = example()
        complete = pilot.check(supply(self.folder, packet, rows), AT)
        self.assertEqual((complete["blockers"], complete["activation"], complete["effectiveUntil"]), ([], False, AT+300))
        packet["kind"] = "assessment"
        self.assertIn("wrong source, kind", self.inspect(packet, rows))

    def test_the_earlier_recording_is_read_at_its_new_place_and_nowhere_else(self):
        """The manifest keeps the name from its pin. The bytes decide as before, and no second copy can stand in."""
        new = "build/orchestration/campaigns/campaign_evidence/records/the-return.json"
        bytes_, manifest = (pilot.ROOT / new).read_bytes(), pilot.document(pilot.SOURCE)
        self.assertEqual(hashlib.sha256(bytes_).hexdigest(), manifest["partial"]["sha256"])
        said = "Q113 prior sequence · no scenario, 4 stand-ins, Q112 version missing. Replace with a demonstrated run."
        lost = "Q113 prior sequence missing or changed. Supply its owner’s updated result."

        def put(name, data):
            (self.folder / name).parent.mkdir(parents=True, exist_ok=True)
            (self.folder / name).write_bytes(data)

        def last(name=pilot.EARLIER):
            source = self.folder / "manifest.json"
            source.write_text(json.dumps(dict(manifest, partial=dict(manifest["partial"], file=name))))
            with patch.object(pilot, "ROOT", self.folder), patch.object(pilot, "SOURCE", source):
                return pilot.check(pilot.PACKAGE / "incomplete.json", AT)["blockers"][-1]

        self.assertEqual(manifest["partial"]["file"], pilot.EARLIER)
        self.assertEqual(pilot.check(pilot.PACKAGE / "incomplete.json", AT)["blockers"][-1], said, "in this checkout, word for word")
        put(pilot.EARLIER, bytes_)
        self.assertEqual(last(), lost, "only the old place has it")
        put(new, bytes_[:-2] + bytes([bytes_[-2] ^ 1]) + bytes_[-1:])
        self.assertEqual(last(), lost, "one byte differs at the new place, and the old one still has the right bytes")
        put(new, bytes_)
        self.assertEqual(last(), said)
        for other in ("factory/campaign_evidence/records/two-pauses.json", "factory/campaign_evidence/records/unknown.json", "factory/campaign_evidence/records/../records/the-return.json/../x.json",
                      "factory/campaign_evidence/../campaign_evidence/records/the-return-2.json", "../the-return.json"):
            with self.subTest(other):
                self.assertEqual(last(other), lost)
        put("build/orchestration/campaigns/campaign_evidence/records/two-pauses.json", bytes_)
        self.assertEqual(last("factory/campaign_evidence/records/two-pauses.json"), lost, "another listed name isn't looked up, whatever lies at its new place")
        (self.folder / new).unlink()
        (self.folder / new).symlink_to(self.folder / pilot.EARLIER)
        self.assertEqual(last(), lost, "a link to the old place")

    def test_altering_one_observation_changes_the_reason_even_with_a_fresh_file_digest(self):
        for name, field, bad, reason in (
            ("software", "build", key("different"), "stale build"),
            ("software", "bundles", {}, "reader build mismatch"),
            ("delivery", "receipt", "pending", "placeholder receipt"),
            ("delivery", "receipt", "0"*64, "placeholder receipt"),
            ("selection", "edition", 3, "Q119 · wrong edition"),
            ("selection", "claim", key("other"), "readiness claim"),
            ("routes", "manager", key("replacement"), "verified manager"),
            ("grant", "revoked", True, "permission slot"),
            ("grant", "limits", {}, "wrong signed limits"),
            ("grant", "tenure", 3, "permission slot"),
            ("grant", "stopGeneration", 6, "permission slot"),
            ("review", "validUntil", AT, "stale or future"),
            ("restore", "preservedHead", None, "preserved private head"),
            ("restore", "vault", False, "cold recovery"),
            ("restore", "uncertainWriterReconciled", False, "writer reconciliation"),
            ("retention", "trialRefs", False, "retention"),
            ("isolation", "reserved", [], "workspace isolation"),
            ("retention", "preservedHead", commit("other"), "preserved private head"),
            ("outcomes", "required", {}, "outcome map"),
            ("suite", "named", {"whole": "passed", "json": "passed"}, "named check missing"),
            ("suite", "omitted", ["one"], "slower decision outstanding"),
            ("independent", "verifier", key("lab"), "independent verification"),
            ("rehearsal", "standIns", ["writer"], "stand-ins"),
            ("release", "pending", ["unknown"], "explicit release"),
            ("correction", "prior", "unknown", "settled prior return"),
            ("combined", "byParent", None, "reconcile the two writer"),
        ):
            with self.subTest(name=name, field=field):
                packet, rows = example()
                row = rows[name]
                (row if field in row else row["facts"])[field] = bad
                self.assertIn(reason, self.inspect(packet, rows))

    def test_one_receipt_cannot_cover_other_work_or_failed_checks(self):
        packet, rows = example()
        first, second = rows["review"]["facts"]["reviews"].values()
        second["worker"] = first["worker"]
        self.assertIn("repeated review", self.inspect(packet, rows))
        for field, value, reason in (("checks", key("failed checks"), "combined check digest"),
                                     ("exceptions", ["unsettled"], "unresolved exceptions"),
                                     ("generation", 3, "manager or membership")):
            packet, rows = example()
            facts = rows["combined"]["facts"]
            receipt = facts["byParent"]
            doc = receipt["evidence"]["campaignReturn"]
            doc[field] = value
            del doc["submission"]
            doc["submission"] = "commit/" + key(doc)
            facts["sent"] = writer.attempt(doc)
            receipt.update(attempt=key(facts["sent"]), submission=doc["submission"])
            facts.update(bySubmission=receipt, landings=[doc["submission"]])
            self.assertIn(reason, self.inspect(packet, rows))

    def test_no_placeholder_for_an_owner_commit_or_signed_limit(self):
        for field in ("base", "folder", "assignment"):
            packet, rows = example()
            proposal = packet["subject"]["proposal"]
            (proposal if field == "base" else proposal["members"][0])[field] = "0" * (40 if field == "base" else 64)
            self.assertIn("placeholder " + field, self.inspect(packet, rows))
        packet, rows = example()
        packet["subject"]["permission"]["limits"]["messages"] = 61
        self.assertIn("excessive campaign limits", self.inspect(packet, rows))

    def test_exact_scope_time_cut_and_files_are_required(self):
        packet, rows = example()
        self.assertEqual(self.inspect(packet, rows, AT+299), "")
        self.assertIn("expired", self.inspect(packet, rows, AT+300))
        packet["subject"]["stopAt"] = AT
        self.assertIn("exercise stopped", self.inspect(packet, rows))
        packet, rows = example()
        del rows["capture"]
        self.assertIn("custody/capture · no result", self.inspect(packet, rows))
        packet["subject"]["proposal"]["edition"] += 1
        self.assertIn("wrong edition", self.inspect(packet, rows))
        packet, rows = example()
        path = supply(self.folder, packet, rows)
        (self.folder / "review.json").write_text("{}")
        self.assertIn("source bytes changed", str(pilot.check(path, AT)["blockers"]))
        (self.folder / "review.json").unlink()
        self.assertIn("missing or redirected", str(pilot.check(path, AT)["blockers"]))
        link = self.folder / "other.json"
        link.symlink_to(path)
        with self.assertRaisesRegex(ValueError, "redirected"):
            pilot.check(link, AT)

    def test_stop_before_issue_after_a_lost_response_and_after_the_one_acceptance(self):
        _, rows = example()
        facts = rows["combined"]["facts"]
        sent, landed = facts["sent"], facts["bySubmission"]
        self.assertIn("pause before", pilot.reversal(sent, None, None, None, on_line=False))
        self.assertIn("abandon", pilot.reversal(sent, None, None, None, on_line=False, withdrawn=True))
        self.assertIn("keep the reservations", pilot.reversal(sent, "unknown", None, None, on_line=False))
        self.assertIn("abandon", pilot.reversal(sent, "unknown", None, None, on_line=False, withdrawn=True))
        with self.assertRaisesRegex(ValueError, "reconcile"):
            pilot.reversal(sent, "unknown", None, landed, on_line=True)
        with self.assertRaisesRegex(ValueError, "reconcile"):
            pilot.reversal(dict(sent, expectedBase=commit("wrong")), "unknown", landed, landed, on_line=True)
        for reply in ("unknown", "accepted"):
            self.assertIn("preserve the accepted history", pilot.reversal(sent, reply, landed, landed, on_line=True))
        landed["evidence"]["integrity"]["errors"] = False
        with self.assertRaisesRegex(ValueError, "reconcile"):
            pilot.reversal(sent, "accepted", landed, landed, on_line=True)
