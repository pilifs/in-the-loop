"""Synthetic release checks. No remote, credential or existing journal is an input."""
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import subprocess
from unittest.mock import patch
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.session_release_fixture import ONE, TWO, REPO, alias, binding, event, example, ref, request
from factory.base.places import scratch
from factory.services import session_journal, session_events, session_release as release, session_release_git
from factory.services.session_history import Incomplete, digest, encode
from factory.services.session_release_delivery import Blocked, Delivery, Interrupted, approved, worker
from cost_tier import cost  # noqa: F401


class Promotion(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(scratch("session-release-test-")))
        env = session_journal._environment(root)
        env.update(ITL_UNDER_TEST="1", PYTHONDONTWRITEBYTECODE="1")
        env["PATH"] += os.pathsep + str(Path(shutil.which("node")).parent)
        self.enterContext(patch.dict(os.environ, env, clear=True))
        archive = Path(__file__).resolve().parents[1] / "llm-dlc/tools/artifacts.py"
        empty = subprocess.check_output([sys.executable, str(archive), "list", "--offline", "--json"],
                                        cwd=root, timeout=5)
        self.assertEqual(json.loads(empty), [])

    # guards: esc-94b9a4cadc024edba35fbc3a8c7e384d
    @cost("tool")
    def test_actual_worker_including_cache_races_and_rollback(self):
        result = worker()
        self.assertIs(result["passed"], True)
        self.assertGreaterEqual(result["checked"], 33)
        self.assertEqual(result["hits"], 1)
        self.assertEqual(result["cached"], 0)

    @cost("tool")
    def test_atomic_ref_and_recovery_on_a_mixed_merge(self):
        with example() as t:
            p, d, r = t.plan, t.delivery, t.service
            self.assertEqual((len(p.revisions), len(p.members), p.excluded, len(p.jobs)), (3, 5, 3, 1))
            self.assertIn(t.side, p.revisions)
            self.assertEqual(t.git.refs(), (t.base, t.head))
            old = t.member("old")
            self.assertNotEqual(old.item.key, old.original)
            self.assertIn(b"[hidden]", t.render(old))
            self.assertNotIn(b"invented-fragment", t.render(old))
            self.assertEqual({m.name for m in p.members}, {"old", "child", "neighbor", ref(11), ref(31)})
            with self.assertRaises(Blocked):
                r.promote(person=False)
            r.stage("legacy")
            self.assertFalse(d.served)
            with self.assertRaises(Blocked):
                r.verify_read("child")
            t.late()
            d.fail.update(("put", "git"))
            for lost in ("put", "git"):
                with self.assertRaisesRegex(Interrupted, lost):
                    r.promote(person=True)
            self.assertEqual(t.git.refs(), (t.head, t.head))
            self.assertTrue(t.git.published(t.base, t.head, p.receipt()))
            with self.assertRaises(ValueError):
                t.git.published(t.base, t.head, b"other")
            inventory = deepcopy([s.objects for s in d.origins.values()])
            effects = list(d.effects)
            self.assertEqual(r.promote(person=True), "recovered")
            self.assertEqual(inventory, [s.objects for s in d.origins.values()])
            self.assertEqual(effects, d.effects)
            self.assertEqual(len([e for e in effects if e[0] == "attempt"]), 10)
            self.assertLess(d.origins["replacement"].work["putBytes"], d.origins["legacy"].work["putBytes"])
            for cut, data in ((ref(11), ONE), (ref(31), TWO)):
                self.assertEqual(r.verify_read(cut), (digest(data), len(data)))
                self.assertEqual(session_events.replay(REPO, t.events).status(cut, "public", "read"), "verified")
            self.assertNotIn(approved(alias(2), TWO + b'{"later":true}\n').key, inventory[1])

    @cost("tool")
    def test_legacy_only_and_event_only(self):
        for mode in ("legacy", "events"):
            with self.subTest(mode=mode), example(mode) as t:
                self.assertEqual(t.service.promote(person=True), "promoted")
                self.assertEqual(len(t.delivery.served), 3)

    @cost("tool")
    def test_the_complete_range_and_every_source_must_agree(self):
        with example() as t:
            original = t.doc
            for drop in ("child", "neighbor", ref(11)):
                t.doc = deepcopy(original)
                del t.doc["approvals"][drop]
                t.doc["required"].remove(drop)
                t.doc["occurrences"] = [r for r in t.doc["occurrences"] if r["occurrence"] != drop]
                t.pin = digest(encode(t.doc))
                with self.assertRaises((Blocked, Incomplete)):
                    t.freeze()
            for key in ("jobs", "revisions", "coverage"):
                t.doc = deepcopy(original)
                t.doc[key].clear()
                t.pin = digest(encode(t.doc))
                with self.assertRaises(Blocked):
                    t.freeze()
            t.doc = original
            with self.assertRaises(Blocked):
                t.freeze()
            self.assertFalse(t.delivery.attempts)

    @cost("tool")
    def test_history_layouts_and_digestless_legacy_reference(self):
        with session_release_git.rehearsal() as git:
            base = git.commit()
            for folder in ("traces", "changes/traces", "llm-dlc/traces"):
                doc = dict(log=dict(sha256=digest(ONE)), logs={digest(TWO): dict(withdrawn=True)})
                rev = git.commit((base,), {f"{folder}/sid/manifest.json": encode(doc)})
                self.assertEqual(git.inventory(base, rev), ({("sid", digest(ONE))}, set(), {("sid", digest(TWO))}))
            with self.assertRaises(ValueError):
                git.inventory(base, git.commit((base,), trailers=[("sid", None)]))

    @cost("tool")
    def test_missing_job_and_log_receipts_prevent_any_put(self):
        for name in ("work", "old", "corrected", ref(31)):
            with self.subTest(name=name), example() as t:
                t.custody.lose(name)
                with self.assertRaises(ValueError):
                    t.service.promote(person=True)
                self.assertFalse(t.delivery.attempts)

    @cost("tool")
    def test_tests_private_review_and_a_second_workspace(self):
        with example() as t:
            for key, wrong in (("tested", t.side), ("passed", False), ("decision", "other"),
                               ("reviewed", None), ("scan", t.side), ("workspaces", {"one": set()})):
                t.rights[key], prior = wrong, t.rights[key]
                with self.assertRaises(Blocked):
                    t.service.promote(person=True)
                t.rights[key] = prior
            t.rights["workspaces"]["two"].add(t.member("old").original)
            with self.assertRaises(Blocked):
                t.service.promote(person=True)
            t.rights["workspaces"]["two"].clear()
            with self.assertRaises(Blocked):
                t.service.promote(person=True)
            self.assertEqual(t.delivery.denied[t.member("old").original], "withdrawn")
            self.assertFalse(t.delivery.attempts)

    @cost("tool")
    def test_hold_clear_and_rehold_at_last_visibility_boundary(self):
        with example("events") as t:
            first = dict(id="H1", state="waits", sessions=[])
            other = dict(id="H2", state="kept", sessions=[ref(2), ref(8)])
            t.rights["holds"] = [first, other]
            for hold in (first, other):
                with self.assertRaises(Blocked):
                    t.service.promote(person=True)
                hold["state"] = "cleared"
            self.assertFalse(t.delivery.attempts)

            def after_readback():
                if t.delivery.served:
                    first["state"] = "waits"
            with self.assertRaises(Blocked):
                t.service.promote(person=True, wait=after_readback)
            self.assertEqual(t.git.refs(), (t.base, t.head))
            self.assertEqual(session_events.replay(REPO, t.events).status(ref(11), "public", "read"), "requested")

    @cost("tool")
    def test_staging_withdrawal_fences_the_pending_put(self):
        with example("events") as t:
            key = t.member(ref(11)).original
            with self.assertRaises(Blocked):
                t.service.stage("legacy", wait=lambda: t.service.remove(key, person=True, withdrawal=True))
            self.assertFalse(t.delivery.attempts)
            with self.assertRaises(Blocked):
                t.service.promote(person=True)
            self.assertFalse(t.delivery.origins["legacy"].objects)

    @cost("tool")
    def test_conflicting_body_and_wrong_destination_never_verify(self):
        with example("legacy") as t:
            d = t.delivery
            old, new = d.origins.values()
            t.service.stage("legacy")
            with self.assertRaises(Blocked):
                new.get(old.reader, t.member("old").item.key)
            item = t.member("old").item
            new.objects[item.key] = ()
            with self.assertRaises(Blocked):
                t.service.promote(person=True)
            self.assertFalse(d.served)
            d.route("legacy", 2)
            with self.assertRaises(Blocked):
                t.service.promote(person=True)
            with self.assertRaises(Blocked):
                d.route("replacement", 2)

    @cost("tool")
    def test_withdrawal_reaches_longer_cut_but_not_shared_neighbor(self):
        with example() as t:
            r, d = t.service, t.delivery
            r.stage("legacy")
            r.promote(person=True)
            first, tail = t.member(ref(11)), t.member(ref(31))
            del t.bodies[first.name], t.bodies[tail.name]
            with self.assertRaises(Blocked):
                r.remove(first.original, person=False, withdrawal=True)
            self.assertFalse(d.denied)
            d.fail.add("purge")
            with self.assertRaises(Interrupted):
                r.remove(first.original, person=True, withdrawal=True)
            self.assertEqual(d.pending, {first.original, tail.original})
            self.assertEqual(set(r.restricted), {first.name, tail.name})
            self.assertFalse(r.owed)
            d.fail.clear()
            d.cleanup()
            self.assertFalse(d.pending)
            for m in (first, tail):
                with self.assertRaises(Blocked):
                    r.verify_read(m.name)
                self.assertEqual(session_events.replay(REPO, t.events).status(m.cut, "public", "read"), "withdrawn")
                for store in d.origins.values():
                    self.assertIsNone(store.get(store.reader, m.original))
            self.assertEqual(r.verify_read("neighbor"), (digest(ONE), len(ONE)))
            for name in ("legacy", "replacement"):
                effects = [op for op, origin, key in d.effects if origin == name and key == tail.original]
                self.assertEqual(effects[-3:], ["delete", "purge", "absent"])

    @cost("tool")
    def test_unpublication_restore_and_unknown_withdrawals(self):
        with example() as t:
            r, d = t.service, t.delivery
            r.stage("legacy")
            r.promote(person=True)
            old = t.member("old")
            r.remove(old.item.key, person=True, withdrawal=False)
            self.assertEqual(d.denied, {old.original: "unpublished", old.item.key: "unpublished"})
            self.assertFalse(r.restricted)
            self.assertTrue(t.git.published(t.base, t.head, t.plan.receipt()))
            with self.assertRaises(Blocked):
                r.verify_read("old")
            previous, _ = r.backup()
            unknown = approved(alias(90), ONE).key
            r.remove(unknown, person=True, withdrawal=True)
            body, pin = r.backup()
            fresh = release.Release(t.plan, t.git, t.events, t.custody, Delivery("replacement", 1),
                                    lambda: t.rights, t.render)
            with self.assertRaises(Blocked):
                fresh.restore(previous, pin)
            with self.assertRaises(Blocked):
                fresh.promote(person=True)
            fresh.restore(body, pin)
            self.assertEqual(fresh.delivery.denied[unknown], "withdrawn")
            self.assertEqual(fresh.promote(person=True), "recovered")
            self.assertFalse(fresh.delivery.attempts)
            self.assertFalse(fresh.delivery.served)

    # guards: esc-94d3f11c7c1447179823819516a1d584
    @cost("tool")
    def test_withdrawal_follows_revisions_both_ways_then_only_longer_cuts(self):
        with example("events") as t:
            previous = ref(11)
            for number in (120, 160):
                data = encode({"corrected": number}) + b"\n"
                new = t.git.commit((t.head,))
                release.checkpoint(t.git, t.head, new, new)
                t.head = new
                cut = ref(number)
                t.events.append(event(number, "CutRevised", revises=previous, normalizer=ref(101),
                                      redaction=ref(number+1), decisions=ref(103), length=len(data), digest=digest(data)))
                t.events.extend(binding(number+2, cut, new, new))
                t.events.extend(list(session_events.replay(REPO, t.events).joins()))
                t.custody.put(cut, data)
                accepted = session_events.replay(REPO, t.events).required(new)["binding"]
                t.events.extend(request(number+10, cut, accepted, data))
                t.add(cut, 2, data, "itl", [new], kind="successor", current=False)
                t.doc["coverage"][new] = [cut]
                previous = cut
            view = session_events.replay(REPO, t.events)
            prefix = session_journal.Prefix(digest(encode(t.events)), len(t.events), view)
            t.prefix = prefix.export()
            t.doc.update(eventHead=prefix.head, seq=prefix.seq, prefix=prefix.digest(), revision=t.head,
                         revisions=list(t.git.range(t.base, t.head)), required=list(t.grants))
            t.pin = digest(encode(t.doc))
            plan = t.freeze()
            family = {m.item.key for m in plan.members if m.cut}
            tail = t.member(ref(31)).item.key
            for key in sorted(family - {tail}):
                self.assertEqual(release.affected(plan.members, {key}), family)
            self.assertEqual(release.affected(plan.members, {tail}), {tail})

    # guards: esc-2ab6eb93729f4378a12a1298fd02fb4b
    @cost("tool")
    def test_workspace_marks_and_interrupted_removals_drain_before_promotion(self):
        with example("legacy") as t:
            service, d = t.service, t.delivery
            service.stage("legacy")
            old = t.member("old")
            t.rights["workspaces"]["two"].add(old.original)
            with self.assertRaises(Blocked):
                service.promote(person=True)
            self.assertNotIn(old.item.key, d.origins["legacy"].objects)
            self.assertFalse(d.pending)
        with example("events") as t:
            service, d = t.service, t.delivery
            unknown = approved(alias(200), ONE).key
            d.fail.add("purge")
            with self.assertRaises(Interrupted):
                service.remove(unknown, person=True, withdrawal=True)
            with self.assertRaises(Interrupted):
                service.promote(person=True)
            self.assertEqual(t.git.refs(), (t.base, t.head))
            d.fail.clear()
            self.assertEqual(service.promote(person=True), "promoted")
            self.assertFalse(d.pending)
            self.assertEqual(d.denied[unknown], "withdrawn")

    @cost("tool")
    def test_missing_restricted_custody_still_denies(self):
        with example("events") as t:
            t.custody.lose(ref(31))
            member = t.member(ref(31))
            with self.assertRaises(ValueError):
                t.service.remove(member.original, person=True, withdrawal=True)
            self.assertIn(member.name, t.service.owed)
            self.assertFalse(t.service.restricted)
            self.assertIn(member.original, t.delivery.denied)

    @cost("tool")
    def test_receipts_and_extra_objects_cannot_cross_the_origin_boundary(self):
        with example("legacy") as t:
            t.service.stage("legacy")
            store = t.delivery.origins["legacy"]
            key = t.member("old").item.key
            store.receipts[key]["store"] = "replacement"
            with self.assertRaises(Blocked):
                t.delivery.reconcile("legacy", t.plan.members, t.bodies)
            store.receipts[key]["store"] = "legacy"
            store.objects["extra"] = store.objects[key]
            with self.assertRaises(Blocked):
                t.delivery.reconcile("legacy", t.plan.members, t.bodies)
