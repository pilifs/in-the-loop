"""Pinned, invented exports. No campaign action, real repository, store or writer."""
from copy import deepcopy
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.refs import JOURNAL, LINE, PREFIX, encoded, key
from factory.campaign_evidence import audit, boundaries, records
from factory.campaign_evidence.__main__ import main
from factory.campaign_rehearsal import examples, objective, reader, scenarios
from factory.rules import campaign_admission as admission, campaign_integration as combination, campaigns
sys.path.append(str(Path(__file__).resolve().parents[1] / "lib/tools"))
from cost_tier import cost  # noqa: E402


def trace(name="the-return"):
    return audit.earlier(name)[0]


def report(kept):
    _, items = audit.earlier(kept["steps"])
    refs = {row["id"] for row in kept["sources"]}
    selected = [f for f in items if f["ref"] in refs]
    # A shortened prefix can end before the commission that supplies this field.
    if not any(r["kind"] == "CampaignQueueEntry" and r["data"]["action"] == "commission" for r in kept["sources"]):
        for item in selected:
            item.pop("requires", None)
    return dict(deepcopy(kept), facts=selected)


def return_with_tail(kept):
    """Add explicit claims for only the invented observations after the last retained freeze."""
    original, items = audit.earlier("the-return")
    frozen = original["sources"][-2]
    doc, vote = frozen["doc"], items[-1]
    facts = items[:-1]
    for row in kept["sources"][len(original["sources"]) - 1:]:
        ref, action = row["id"], row["data"]["action"]
        if action == "verdict":
            facts.append(dict(vote, ref=ref, verdict="yes" if row["doc"]["positive"] else "no"))
        elif action == "pause":
            facts.append(dict(kind="campaign", ref=ref, owner=vote["owner"], state="paused", by="dispatcher"))
        else:
            assert action == "writer"
            facts.append(dict(kind="submit", ref=ref, owner=vote["owner"], id=frozen["id"], base=doc["base"],
                              candidate=doc["candidate"], result=row["doc"]["result"],
                              contains=sorted(m["revision"] for m in doc["members"].values())))
    return dict(kept, facts=facts)


def where(rows, kind, **fields):
    return next(i for i, r in enumerate(rows) if r["kind"] == kind and all(r[k] == v for k, v in fields.items()))


def readback(claim, kept):
    if "facts" not in claim:
        claim = dict(claim, facts=audit.earlier(kept["steps"])[1])
    return audit.run(claim, kept, audit.KEPT[kept["steps"]], full=True)


def extra(kept, action, **fields):
    """Append only a made-up recorded decision to an in-memory copy. Never submit it."""
    source = kept["sources"]
    prior = next(r for r in reversed(source) if r["kind"] == "CampaignDecision")
    data = dict(campaign=prior["data"]["campaign"], generation=1, previous=prior["id"],
                action=action, evidence=key(action), **fields)
    ref = campaigns.event_id(campaigns.DISPATCHER, "CampaignDecision", data)
    source.append(dict(kind="CampaignDecision", seq=source[-1]["seq"]+1, id=ref, data=data,
                       actor=dict(id=campaigns.DISPATCHER["id"])))


class Readback(unittest.TestCase):
    # guards: esc-eb86f425695846818b3ba2f8b5733a1b
    def test_kept_comparisons_use_the_pinned_earlier_sources_and_claims(self):
        # A newer rehearsal may replace its recordings and stop reading this earlier vocabulary.
        for name, supported, missing in (("two-pauses", 31, 15), ("side-by-side", 57, 12), ("the-return", 57, 27)):
            stream = io.StringIO()
            with patch.object(reader, "read", side_effect=AssertionError("requires the old reader")), patch("sys.stdout", stream):
                self.assertEqual(main(["--kept", name]), 3)
            result = json.loads(stream.getvalue())
            self.assertEqual(result["facts"], dict(supported=supported, missing=missing, contradictory=0))
            self.assertFalse(result["contradictions"])
            self.assertTrue({"part-Q112", "part-Q146"} <= set(result["gaps"]))

    def test_native_exports_prove_individual_effects_and_leave_the_demonstration_open(self):
        for name, size in (("two-pauses", 46), ("side-by-side", 69), ("the-return", 84)):
            kept = trace(name)
            before = key(kept)
            result = readback(kept, kept)
            self.assertEqual(result["independent"], "missing")
            self.assertEqual(result["judge"]["verdict"], "no scenario")
            self.assertEqual(result["contradictions"], [])
            self.assertEqual(sum(result["facts"].values()), size)
            self.assertTrue({"part-Q112", "journal-boundary", "substitutions"} <= set(result["gaps"]))
            items = report(kept)["facts"]
            for kind in ("effect", "joined", "review", "campaign"):
                self.assertEqual(result["byFact"][where(items, kind)], "supported")
            for kind in ("grant", "check"):
                self.assertEqual(result["byFact"][where(items, kind)], "missing")
            self.assertEqual(key(kept), before)

    def test_the_extractor_is_a_claim_and_cannot_confirm_itself(self):
        kept = trace()
        claim = report(kept)
        pos = where(claim["facts"], "review")
        claim["facts"][pos]["verdict"] = "no"
        with patch.object(reader, "read", return_value=claim["facts"]) as extract:
            result = audit.run(kept, kept, audit.KEPT[kept["steps"]], full=True)
        extract.assert_called_once()
        self.assertEqual(result["independent"], "contradictory")
        self.assertEqual(result["byFact"][pos], "contradictory")
        self.assertEqual(result["byFact"][pos + 1], "supported")

    def test_different_run_receipt_ref_reuse_revision_swap_and_order(self):
        kept = trace()
        claim = report(kept)
        other = trace("two-pauses")
        swapped = deepcopy(claim)
        swapped["sources"][where(swapped["sources"], "CampaignReceipt")] = other["sources"][where(other["sources"], "CampaignReceipt")]
        self.assertIn("different-source-list", readback(swapped, kept)["contradictions"])
        effects = [i for i, f in enumerate(claim["facts"]) if f["kind"] == "effect"]
        reviews = [i for i, f in enumerate(claim["facts"]) if f["kind"] == "review"]
        for i, j, field in [(effects[1], effects[0], "ref"), (reviews[0], reviews[1], "revision")]:
            changed = deepcopy(claim)
            a, b = (changed["facts"][p] for p in (i, j))
            a[field] = b[field]
            verdict = readback(changed, kept)
            self.assertEqual(verdict["independent"], "contradictory")
            self.assertEqual(verdict["byFact"][i], "contradictory")
            self.assertEqual(verdict["byFact"][effects[-1]], "supported")
        claim["facts"].reverse()
        self.assertIn("fact-source-mismatch", readback(claim, kept)["contradictions"])

    def test_final_stop_hold_extra_effect_and_truncation_cannot_disappear(self):
        original = trace("two-pauses")
        for action, fields in (("pause", {}), ("hold", dict(item=key("held")))):
            longer = deepcopy(original)
            extra(longer, action, **fields)
            extended = report(longer)
            tail = longer["sources"][-1]
            fact = (dict(kind="hold", revision=fields["item"], state="on") if fields else
                    dict(kind="campaign", state="paused", by="dispatcher"))
            extended["facts"].append(dict(fact, ref=tail["id"], owner=tail["data"]["campaign"]))
            full = audit.run(extended, longer, key(longer))
            self.assertEqual(full["contradictions"], [])
            if fields:
                self.assertIn("outstanding-hold", full["gaps"])
            shorter = audit.run(report(original), longer, key(longer))
            self.assertEqual(shorter["independent"], "contradictory")
            self.assertIn("omitted-fact", shorter["contradictions"])
        claim = report(original)
        claim["facts"].append(claim["facts"][0])
        self.assertEqual(readback(claim, original)["independent"], "contradictory")
        cut = deepcopy(original)
        cut["sources"].pop()
        self.assertIn("archive-pin", readback(original, cut)["contradictions"])

    def test_actor_generation_attempt_and_held_input_are_checked_beneath_the_projection(self):
        baseline = trace()
        claim = report(baseline)
        for kind, target, field, change in [
            ("CampaignReceipt", "actor", "id", "invented-outsider"),
            ("CampaignDispatch", "doc", "grant", key("other")),
            ("CampaignDispatch", "assignment", "attempt", 3),
            ("CampaignQueueEntry", "data", "generation", 8),
            ("CampaignIntegration", "doc", "reviewer", key("not-independent"))]:
            damaged = deepcopy(baseline)
            event = next(s for s in damaged["sources"] if s["kind"] == kind)
            obj = event["doc"][target] if target == "assignment" else event[target]
            obj[field] = change
            # Even an independently pinned but internally inconsistent capture fails.
            same = dict(claim, sources=damaged["sources"])
            result = audit.run(same, damaged, key(damaged))
            self.assertEqual(result["independent"], "contradictory", (kind, field))

    def test_part_and_substitution_changes_or_a_claimed_admission_need_records(self):
        kept = trace()
        for field, value in (("tree", "f"*40), ("standIns", []), ("steps", "other"),
                             ("versions", dict(kept["versions"], Q111=None)), ("repository", "c"*32)):
            self.assertIn("different-run", readback(dict(kept, **{field: value}), kept)["contradictions"])
        claim = report(kept)
        submit = where(claim["facts"], "submit")
        self.assertEqual(readback(claim, kept)["byFact"][submit], "missing")
        claim["facts"][submit]["result"] = "accepted"
        self.assertEqual(readback(claim, kept)["byFact"][submit], "contradictory")

    def test_full_output_uses_ordinal_positions_and_fixed_diagnostics_only(self):
        kept = trace()
        result = io.StringIO()
        with patch("sys.stdout", result):
            self.assertEqual(main(["--kept", "the-return", "--full"]), 3)
        self.assertEqual(json.loads(result.getvalue()), readback(kept, kept))
        for word in ("invented-", "harbour", "campaign-fixture", kept["tree"], kept["sources"][0]["id"]):
            self.assertNotIn(word, result.getvalue())
        self.assertEqual(audit.run(dict(kept, facts=[{"ref":"private body"}]), None, None)["independent"], "missing")

    def test_journal_run_repository_inputs_and_end_must_agree_even_with_a_new_pin(self):
        # Use the real recorded prefix. The raw wrapper is a stand-in to exercise the export contract.
        kept = trace("two-pauses")
        kept["sources"] = kept["sources"][:24]
        rows = []
        for row in kept["sources"]:
            d, kind = row["data"], row["kind"]
            inputs = (sorted(m["assignment"] for m in d["members"]) if kind == "CampaignAdmitted"
                      else [d["member"]] if kind == "PairHandoff" else [d["previous"]] if "previous" in d else [])
            rows.append(dict(seq=row["seq"], event=dict(id=row["id"], version=1, kind=kind, data=d,
                                                       actor=records.actor(row), inputs=inputs)))
        raw = dict(rows=rows, through=len(rows), head=key("through 24"))
        repo = "a"*32
        run = key([repo, raw["head"], raw["through"], audit.metadata(kept), key(kept["sources"])])
        archive = dict(format="campaign-evidence/1", record=kept, journal=raw, run=run, repository=repo)
        claim = dict(report(kept), run=run, repository=repo)
        positive = audit.run(claim, archive, key(archive), full=True)
        self.assertEqual(positive["byFact"], ["supported"]*3)
        self.assertNotIn("journal-boundary", positive["gaps"])
        for changed in (dict(raw, rows=rows[:-1]), dict(raw, rows=rows + [rows[-1]]),
                        dict(raw, head=key("different cut")), dict(raw, through=23)):
            other = dict(archive, journal=changed)
            self.assertEqual(audit.run(claim, other, key(other))["independent"], "contradictory")
        rows[-1]["event"]["inputs"] = [key("another decision")]
        self.assertEqual(audit.run(claim, archive, key(archive))["independent"], "contradictory")

    def test_an_unresolved_attempt_is_not_turned_into_a_success(self):
        full = trace("side-by-side")
        found = next(i for i, r in enumerate(full["sources"]) if r["kind"] == "CampaignReceipt"
                     and r["data"]["result"] == "unknown")
        prefix = dict(full, sources=full["sources"][:found+1])
        observed = audit.run(report(prefix), prefix, key(prefix))
        self.assertIn("unresolved-delivery", observed["gaps"])
        self.assertNotIn("unresolved-delivery", readback(full, full)["gaps"])
        self.assertEqual(audit.run(report(full), prefix, key(prefix))["independent"], "contradictory")

    def test_omitting_an_input_change_leaves_the_superseded_review_unexplained(self):
        kept = trace("two-pauses")
        earlier = report(kept)
        source = kept["sources"]
        last = next(r for r in reversed(source) if r["kind"] == "CampaignQueueEntry")
        decision = next(r for r in reversed(source) if r["kind"] == "CampaignDecision")
        data = dict(action="input", campaign=last["data"]["campaign"], generation=last["data"]["generation"],
                    membership=decision["id"], previous=last["id"], reason=key("late change"),
                    content=key("new input"), task=last["data"]["task"])
        observer = records.queue.OBSERVER
        source.append(dict(id=records.queue._identity(observer, data), kind="CampaignQueueEntry",
                           seq=last["seq"]+1, actor=dict(id=observer["id"]), data=data))
        claim = report(kept)
        claim["facts"].append(dict(kind="task", ref=source[-1]["id"], owner=data["campaign"], state="superseded",
                                   task=data["task"].rsplit("/", 1)[-1], by=observer["id"], why="its input changed"))
        result = audit.run(claim, kept, key(kept), full=True)
        self.assertEqual(result["contradictions"], [])
        self.assertEqual(result["byFact"][-1], "supported")
        self.assertIn("omitted-fact", audit.run(earlier, kept, key(kept))["contradictions"])

    def test_a_combined_verdict_cannot_be_given_by_the_manager_or_moved_between_freezes(self):
        kept = trace()
        for variation in ("manager", "subject"):
            other = deepcopy(kept)
            rows = other["sources"]
            vote = rows[-1]
            self.assertEqual(vote["data"]["action"], "verdict")
            if variation == "manager":
                vote["actor"] = rows[-2]["actor"]
            else:
                vote["doc"]["subject"] = next(r["id"] for r in rows if r["data"].get("action") == "freeze")
                vote["data"]["document"] = key(vote["doc"])
            prior = rows[-2]["id"]
            inputs = sorted([prior, vote["data"]["membership"], vote["data"]["branch"]])
            vote["id"] = key(["CampaignIntegration", records.actor(vote), vote["data"], inputs])
            claim = dict(other, facts=report(kept)["facts"])
            claim["facts"][-1]["ref"] = vote["id"]
            result = audit.run(claim, other, key(other))
            self.assertEqual(result["independent"], "contradictory")

    def test_a_later_no_replaces_the_combined_verdict_before_admission(self):
        for reversed_vote in (False, True):
            kept = trace()
            rows = kept["sources"]
            vote = rows[-1]
            subject = vote["doc"]["subject"]
            for action in (["unknown", "no", "accepted"] if reversed_vote else ["unknown", "accepted"]):
                # Only invented records appended to the kept prefix. No writer is called.
                previous = rows[-1]
                if action == "no":
                    user = vote["actor"]
                    doc = dict(vote["doc"], positive=False)
                else:
                    user = dict(id="campaign-return-fixture")
                    doc = dict(subject=subject, control=vote["doc"]["control"], result=action, evidence=key(action))
                data = dict(vote["data"], action="verdict" if action == "no" else "writer", document=key(doc))
                inputs = sorted([previous["id"], data["membership"], data["branch"]])
                ref = key(["CampaignIntegration", records.actor(dict(actor=user)), data, inputs])
                rows.append(dict(id=ref, kind="CampaignIntegration", data=data, doc=doc,
                                 actor=user, seq=previous["seq"] + 1))
            claim = return_with_tail(kept)
            result = audit.run(claim, kept, key(kept), full=True)
            self.assertEqual(claim["facts"][-1]["result"], "accepted")
            if reversed_vote:
                self.assertEqual(result["independent"], "contradictory")
                self.assertEqual(result["byFact"][-2], "supported")
            else:
                self.assertEqual(result["independent"], "missing")
                self.assertEqual(result["byFact"][-1], "missing")
                self.assertIn("writer-receipt", result["gaps"])


class Disposable(unittest.TestCase):
    @cost("tool")
    def test_illustrative_closure_with_plausible_ids_stays_unverified(self):
        folder = self.enterContext(TemporaryDirectory())
        git = objective.Repository(folder)
        top = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=folder, env=git.env, text=True)
        self.assertEqual(Path(top.strip()), Path(folder).resolve())
        story = examples.example("closure", git)
        claim = dict(scenario="closure", facts=[dict(fact, ref=key("one-placeholder")) for fact in story],
                     versions={name: "a"*40 for name in scenarios.PARTS}, verdict="shown", demonstrates=True)
        result = audit.run(claim, None, None)
        self.assertEqual(result["judge"]["verdict"], "shown")
        self.assertTrue(result["judge"]["reportedDemonstration"])
        self.assertEqual(result["independent"], "missing")
        self.assertEqual(result["facts"]["supported"], 0)
        summary = audit.run(dict(scenario="closure", verdict="shown", counts={"review": 7}), None, None)
        self.assertEqual(summary["independent"], "missing")
        self.assertEqual(summary["judge"]["reported"], "shown")
        self.assertEqual(summary["judge"]["verdict"], "unavailable")

    @cost("tool")
    def test_receipt_has_to_be_in_the_pinned_writer_history_for_this_exact_attempt(self):
        # A descriptor stand-in in disposable Git. No writer, line service or campaign runs.
        directory = Path(self.enterContext(TemporaryDirectory()))
        git = objective.Repository(directory)
        before, candidate = git.named("base"), git.named("time")
        name, repo = "harbour", "a"*32
        (directory / ".git/itl").mkdir()
        (directory / ".git/itl/repository").write_text(repo)
        view = dict(campaign=name, generation=1, version=1, parent="Q701", edition=1,
                    frozen=key("charter"), head=key("membership"), manager=key("manager"))
        frozen = dict(id=key("freeze"), candidate=candidate, base=before, checks=dict(whole="passed"),
                      members=dict(time=dict(revision=candidate)), required=dict(time=key("goal")), exceptions=[])
        vote = dict(id=key("vote"), positive=True, subject=frozen["id"])
        combined = combination.combined(view, frozen, vote)
        with self.assertRaises(audit.ERRORS):
            combination.combined(view, frozen, dict(vote, positive=False))
        receipt = dict(state="accepted", kind="CommitLanded", schema="itl-commit-writer/v1", repository=repo,
                       tree=git.git("show", "--no-patch", "--format=%T", candidate).decode().strip(),
                       parents=[before], submission=combined["submission"],
                       candidate=candidate, attempt=key(admission.attempt(combined)), before=before, after=candidate,
                       evidence=dict(campaignReturn=combined, integrity=dict(status="passed", errors=0)))
        tree = git.git("mktree", given=b"").decode().strip()
        descriptor = git.git("commit-tree", tree, given=encoded(receipt).encode()).decode().strip()
        receipt["descriptor"] = descriptor
        refs = {LINE: candidate, JOURNAL: descriptor}
        for alias in (combined["submission"], "campaign-return/" + view["parent"]):
            refs[PREFIX + "accepted/" + key(alias)] = descriptor
        subprocess.run(["git", "update-ref", "--stdin"], cwd=directory, env=git.env,
                       input="".join(f"create {ref} {oid}\n" for ref, oid in refs.items()),
                       text=True, timeout=5, capture_output=True, check=True)
        evidence = {k: receipt[k] for k in ("submission", "attempt", "before", "after", "candidate", "descriptor")}
        row = dict(id=key("observed"), doc=dict(evidence=key(evidence)))
        source = trace()
        raw = dict(head=key("head"), through=0, rows=[])
        archive = dict(repository=repo, journal=raw, writer=dict(line=candidate, journal=descriptor),
                       run=key([repo, raw["head"], 0, audit.metadata(source), key(source["sources"])]),
                       receipts={row["id"]: receipt})
        partial = boundaries.Boundaries(audit.Audit([]), archive, source, source, None, None)
        partial.admission(row, combined)
        partial.end(0)
        self.assertIn("writer-receipt", partial.audit.gaps)
        self.assertFalse(partial.confirmed)
        bounds = boundaries.Boundaries(audit.Audit([]), archive, source, source, None, directory)
        bounds.sent[frozen["id"]] = admission.attempt(combined)
        bounds.admission(row, combined)
        self.assertEqual(bounds.confirmed, {row["id"]})
        for field, value in (("repository", "b"*32), ("attempt", key("other")), ("descriptor", before),
                             ("candidate", before), ("submission", "commit/" + key("other"))):
            archive["receipts"][row["id"]] = dict(receipt, **{field: value})
            with self.assertRaises(audit.ERRORS):
                bounds.admission(row, combined)
