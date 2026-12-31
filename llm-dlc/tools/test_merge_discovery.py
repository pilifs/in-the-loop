"""Controls on independent coverage, provider pagination and portable receipt identity."""
import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import quote

import merge_discovery as collector
from merge_provider import GitHub, Unavailable, compact_files, changes, instant, utc

START,END,AT = "2026-11-01T00:00:00Z","2026-11-01T00:00:02Z","2026-12-01T00:00:00Z"


def packet():
    p=GitHub()
    p.replay=True
    p.started=AT
    p.tape["startedAt"]=AT
    for k in ("/repos/acme/widget","/repositories/4"):
        put(p,k,{"id":4,"name":"acme/widget"})
    return p


def put(p,key,data):
    p.tape["reads"][key]={"at":p.started,"endpoint":key,"data":data}


def search_key(start,end,page=1):
    last=utc(instant(end)-dt.timedelta(seconds=1))
    q=quote(f"repo:acme/widget is:pr is:merged merged:{start}..{last}",safe="")
    return f"/search/issues?q={q}&per_page=100&page={page}"


def search(rows,total=None,incomplete=False):
    return {"rows":rows,"total":len(rows) if total is None else total,"next":None,"incomplete":incomplete}


class MergeDiscovery(unittest.TestCase):
    def test_recorded_read_cuts_preserve_interruptions_and_withdraw_coverage_on_failure(self):
        import discovery_events
        from factory_events import Group, identity
        journal = collector.Journal(Path(":memory:"), True)
        self.addCleanup(journal.close)
        p = packet()
        collector.enroll(journal, p, "acme/widget", START, "shadow", 900, 60)
        put(p, "/repositories/4/pulls?state=closed&sort=updated&direction=desc&per_page=50&page=1",
            {"rows": [], "next": None})
        collector.run_read(journal, p, 4, "poll")
        put(p, search_key(START, END), search([]))
        def stop(stage):
            if stage == "before-cursor":
                raise InterruptedError
        with self.assertRaises(InterruptedError):
            collector.run_read(journal, p, 4, "reconcile", start=START, end=END, interrupt=stop)
        interrupted = journal.events()
        collector.run_read(journal, p, 4, "reconcile", start=START, end=END)
        good = journal.events()
        p.started = "2026-12-01T00:02:00Z"
        put(p, search_key(START, END), search([], incomplete=True))
        collector.run_read(journal, p, 4, "reconcile", start=START, end=END)
        latest = journal.events()
        latest[-1]["reason"] = "private provider text"
        def scan(events):
            group = Group(None)
            cut = discovery_events.snapshot(group, events)
            for row in group.rows:
                ref = identity(row["source"], row["key"])
                recorded.setdefault(ref, dict(row, id=ref))
            return cut
        def status(cut=None):
            return discovery_events.status(list(recorded.values()), 4, START, END, p.started, cut)

        recorded = {}
        failed = scan(latest)
        confirmed = scan(good)
        pending = scan(interrupted)
        self.assertNotIn("private provider text", json.dumps(list(recorded.values())))
        self.assertEqual(status(pending)["openReads"], [interrupted[-1]["cause"]])
        self.assertEqual(status(confirmed)["intervalCoverage"]["confirmed"], 0)
        self.assertEqual(status()["history"]["cut"], failed)
        self.assertEqual(status()["lastCompleteFrontier"], START)
        with self.assertRaisesRegex(ValueError, "matching start"):
            scan(latest[:-2] + latest[-1:])

        other = collector.Journal(Path(":memory:"), True)
        self.addCleanup(other.close)
        collector.enroll(other, packet(), "acme/widget", START, "execution", 900, 60)
        fresh = scan(other.events())
        with self.assertRaisesRegex(ValueError, "independent"):
            status()
        self.assertEqual(status(fresh)["enrollment"]["mode"], "execution")
        self.assertEqual(status(confirmed)["lastCompleteFrontier"], END)

    def test_shadow_switch_keeps_the_enrollment_cursor_pause_and_reserved_interval(self):
        journal = collector.Journal(Path(":memory:"), True)
        self.addCleanup(journal.close)
        p = packet()
        original = collector.enroll(journal, p, "acme/widget", START, "shadow", 900, 60)
        journal.fact(4, "MergeObserved", "github:4:2", "pr2", number=2, supersedes=None, at=AT,
                     source=[], facts={"locator": "https://github.com/acme/widget/pull/2", "mergedAt": START,
                                       "baseBranch": "2.x", "pin": {"before": "a" * 40, "after": "b" * 40}})
        put(p, "/repositories/4/pulls?state=closed&sort=updated&direction=desc&per_page=50&page=1", {"rows": [], "next": None})
        poll = collector.run_read(journal, p, 4, "poll")
        put(p, search_key(START, END), search([{"number": 2, "url": "https://github.com/acme/widget/pull/2", "merged": START}]))
        self.assertTrue(collector.run_read(journal, p, 4, "reconcile", start=START, end=END)["complete"])
        def view(at):
            return collector.view(journal.events(4), START, END, at)
        later = "2026-12-01T00:01:00Z"
        first = collector.operator(journal, 4, "mode-execution", later, "Qualified pilot")
        self.assertEqual(collector.operator(journal, 4, "mode-execution", later, "Qualified pilot"), first)
        self.assertEqual(view(AT)["rows"][0]["consumerDisposition"], "shadow")
        self.assertEqual(view(later)["rows"][0]["consumerDisposition"], "paused")
        collector.operator(journal, 4, "resume", later, "Admit the bounded registration")
        active = view(later)
        self.assertEqual((active["enrollmentReceipt"], active["enrollment"]["mode"], active["updateWatermark"]),
                         (original["id"], "shadow", poll["watermark"]))
        self.assertEqual(active["rows"][0]["consumerDisposition"], "ready-for-assessment")
        collector.operator(journal, 4, "reserve", later, "Reserved for independent evaluation", START, END)
        collector.operator(journal, 4, "mode-shadow", later, "End pilot")
        self.assertEqual((view(later)["effectiveMode"], view(later)["rows"][0]["consumerDisposition"]), ("shadow", "reserved"))

    def test_a_cap_splits_the_half_open_interval_and_truncation_cannot_confirm_zero(self):
        p=packet()
        middle="2026-11-01T00:00:01Z"
        put(p,search_key(START,END),search([],1001))
        put(p,search_key(START,middle),search([]))
        row={"number":2,"url":"https://github.com/acme/widget/pull/2","merged":middle}
        put(p,search_key(middle,END),search([row]))
        repo={"id":4,"name":"acme/widget"}
        self.assertEqual(p.inventory(repo,START,END),{2:middle})
        for bad in (search([],1),search([],incomplete=True),search([row,row])):
            put(p,search_key(START,END),bad)
            with self.assertRaises(Unavailable):
                p.inventory(repo,START,END)

    def test_empty_windows_require_both_sources_and_a_failed_recheck_reopens_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            j=collector.Journal(Path(tmp)/"journal",True)
            self.addCleanup(j.close)
            p=packet()
            collector.enroll(j,p,"acme/widget",START,"shadow",900,60)
            q=search_key(START,END)
            put(p,q,search([]))
            no_poll=collector.run_read(j,p,4,"reconcile",start=START,end=END)
            self.assertFalse(no_poll["complete"])
            p.started="2026-12-01T00:01:00Z"
            put(p,"/repositories/4/pulls?state=closed&sort=updated&direction=desc&per_page=50&page=1",{"rows":[],"next":None})
            ticks = collector.poll_due(j, lambda: p)
            self.assertEqual([(row["repo"], row["complete"]) for row in ticks["polls"]], [(4, True)])
            self.assertEqual(collector.poll_due(j, lambda: p)["polls"], [])
            p.started="2026-12-01T00:02:00Z"
            ok=collector.run_read(j,p,4,"reconcile",start=START,end=END)
            self.assertEqual(ok["confirmed"],0)
            v=collector.view(j.events(4),START,END,p.started)
            self.assertEqual(v["lastCompleteFrontier"],END)
            self.assertIsNone(v["pinnedRate"])
            self.assertIn("unavailable",collector.markdown(v))
            old=p.started
            put(p,q,search([],incomplete=True))
            p.started="2026-12-01T00:03:00Z"
            failure=collector.run_read(j,p,4,"reconcile",start=START,end=END)
            self.assertEqual((failure["complete"],failure["source"]),(False,q))
            current=collector.view(j.events(4),START,END,p.started)
            self.assertEqual((current["lastCompleteFrontier"],current["updateWatermark"]),(START,"2026-12-01T00:01:00Z"))
            self.assertEqual(collector.view(j.events(4),START,END,old)["lastCompleteFrontier"],END)

    def test_a_snapshot_restores_once_and_detects_different_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            j=collector.Journal(root/"a.sqlite",True)
            self.addCleanup(j.close)
            p=packet()
            collector.enroll(j,p,"acme/widget",START,"shadow",900,60)
            events=j.events(4)
            bundle=root/"export"
            m=collector.export(events,collector.view(events,START,END,AT),bundle,"a"*40,None,{})
            other=collector.Journal(root/"b.sqlite",True)
            self.addCleanup(other.close)
            # Replace the file after the verified read. This restore must use exactly the bytes it checked.
            raw = (bundle/"journal.json").read_bytes()
            changed = json.loads(raw)
            changed["operations"][0]["config"]["cadenceSeconds"] = 123
            read = Path.read_bytes

            def replaced(path):
                content = read(path)
                if path.name == "journal.json":
                    path.write_text(json.dumps(changed))
                return content

            with patch.object(Path, "read_bytes", replaced):
                self.assertEqual(collector.restore(other,bundle,m["snapshotDigest"])["restored"],1)
            self.assertEqual(other.events(4), events)
            with self.assertRaisesRegex(ValueError, "digest"):
                collector.restore(other,bundle,m["snapshotDigest"])
            (bundle/"journal.json").write_bytes(raw)
            (bundle/"catalog.json").write_text("{}")
            _, catalog = collector.restore_with_catalog(other, bundle, m["snapshotDigest"])
            self.assertIsNone(catalog, "a catalog outside the manifest is not part of this snapshot")
            self.assertEqual(collector.restore(other,bundle,m["snapshotDigest"])["restored"],0)
            self.assertEqual(other.events(4),events)
            (bundle/"roster.json").write_text("{}\n")
            with self.assertRaisesRegex(ValueError,"digest"):
                collector.restore(other,bundle,m["snapshotDigest"])

    def test_a_compact_patch_preserves_the_resolvers_file_and_content_discriminator(self):
        src={"filename":"new","previous_filename":"old","status":"renamed","sha":"b"*40,
             "additions":1,"deletions":1,"patch":"@@ -1 +1 @@\n-a\n+b"}
        disk=json.loads(json.dumps(compact_files([src])))
        self.assertEqual(changes(disk),changes(compact_files([{**src,"patch":src["patch"].replace("-1 +1","-7 +7")}])))
        self.assertNotEqual(changes(disk),changes(compact_files([{**src,"patch":src["patch"].replace("+b","+c")}])))
        with self.assertRaisesRegex(ValueError,"untruncated"):
            changes(compact_files([{**src,"additions":2}]))
        with self.assertRaisesRegex(ValueError,"duplicate"):
            changes(disk+disk)

    def test_every_recorded_enrollment_can_be_repeated(self):
        records = sorted((collector.ROOT / "verification/experiments").glob("merge*/*/journal.json"))
        self.assertGreaterEqual(len(records), 5)
        for record in records:
            first = next(e for e in json.loads(record.read_text())["operations"] if e["kind"] == "MergeEnrollment")
            c, p = first["config"], packet()
            put(p, f"/repos/{c['originalName'].lower()}", {"id": c["numericId"], "name": c["originalName"]})
            put(p, f"/repositories/{c['numericId']}", {"id": c["numericId"], "name": c["originalName"]})
            journal = collector.Journal(Path(":memory:"), True)
            self.addCleanup(journal.close)
            again = [collector.enroll(journal, p, c["originalName"], c["start"], c["mode"], c["cadenceSeconds"], c["overlapSeconds"])
                     for _ in range(2)]
            self.assertEqual([e["config"] for e in again], [c, c], record.parent.name)

    def test_an_older_capture_and_a_conflicting_enrollment_cannot_replace_current_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            j=collector.Journal(Path(tmp)/"journal",True)
            self.addCleanup(j.close)
            p=packet()
            e=collector.enroll(j,p,"acme/widget",START,"execution",900,60)
            self.assertEqual(collector.enroll(j,p,"acme/widget",START,"execution",900,60),e)
            with self.assertRaisesRegex(ValueError,"different enrollment"):
                collector.enroll(j,p,"acme/widget",START,"shadow",900,60)
            put(p,"/repositories/4/pulls?state=closed&sort=updated&direction=desc&per_page=50&page=1",{"rows":[],"next":None})
            collector.run_read(j,p,4,"poll")
            p.started=END
            with self.assertRaisesRegex(ValueError,"backwards"):
                collector.run_read(j,p,4,"poll")
            self.assertEqual(len(collector.successful(j.events(4),"poll")),1)
