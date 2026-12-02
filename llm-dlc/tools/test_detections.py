#!/usr/bin/env python3
"""Tests for detections.py: what a scan found, kept by the content's digest for the whole machine, apart from what
anyone decided about it. Every literal, address and value here is made up.
Run: python3 llm-dlc/tools/test_detections.py"""
from __future__ import annotations

import re
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import detections
import redactor
import sync

USER = "qzuser"
PAIRS = [("/ho" + "me/" + USER, "~", 0, "home"), ("zorbhost", "host", re.I, "hostname")]
IP = "203.0." + "113.7"
LINE = '{"ip":"' + IP + '"}\n'


class MadeUp(sync.Redactor):
    """sync's Redactor with the made-up literals of these tests instead of this machine's."""

    def __init__(self, reviewed=None, pairs=PAIRS):
        redactor.Redactor.__init__(self, (pairs, USER), reviewed or {})


class Store(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state = Path(self.tmp.name) / "state"
        patch = mock.patch.object(sync, "SCAN_CACHE", self.state / "scan-cache.json")
        patch.start()
        self.addCleanup(patch.stop)

    def scans(self, redact=None, trusted=True):
        return sync.ScanCache(redact or MadeUp(), trusted=trusted)

    def counted(self, redact):
        """The redactor's scans from here on, as the texts they read."""
        seen, real = [], redact.raw_hits
        redact.raw_hits = lambda text: (seen.append(text), real(text))[1]
        return seen

    def test_a_result_is_found_by_digest_scope_rules_and_literals_and_by_nothing_less(self):
        path = self.state / detections.NAME
        store = detections.Detections(path, "rules-1", "literals-1")
        store.put("d" * 64, detections.TRACE_LOG, {"leaks": {}, "review": {"public-ip": {"f" * 32: ["20…7", 2]}}}, 40, "s1")
        found = store.get("d" * 64, detections.TRACE_LOG, 40)
        self.assertEqual((found["bytes"], found["session"], found["review"]), (40, "s1", {"public-ip": {"f" * 32: ["20…7", 2]}}))
        self.assertIsNone(store.get("d" * 64, detections.TRACE_LOG, 41))        # not the bytes the entry was made from
        self.assertIsNone(store.get("d" * 64, "git-blob/4/1"))                  # another exposure: scanned for itself
        self.assertIsNone(store.get("e" * 64, detections.TRACE_LOG))
        for scanner, literals in (("rules-2", "literals-1"), ("rules-1", "literals-2")):
            self.assertIsNone(detections.Detections(path, scanner, literals).get("d" * 64, detections.TRACE_LOG))
        audit = detections.Detections(path, "rules-1", "literals-1", trusted=False)  # a full audit reads nothing kept
        self.assertEqual((audit.get("d" * 64, detections.TRACE_LOG), audit.many(["d" * 64], detections.TRACE_LOG)), (None, {}))
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        # One exposure class can be dropped alone, and all of them when it is not known which a change touched.
        store.put("a" * 40, "git-blob/4/1", {"found": {}})
        self.assertEqual((store.forget("git-blob/4/1"), store.count()), (1, 1))
        self.assertEqual((store.forget(), store.count()), (1, 0))
        # A store that cannot be opened is a cache that is not there, never an error.
        (self.state / "folder").mkdir()
        broken = detections.Detections(self.state / "folder", "rules-1", "literals-1")
        broken.put("d" * 64, detections.TRACE_LOG, {"leaks": {}, "review": {}})
        self.assertIsNone(broken.get("d" * 64, detections.TRACE_LOG))

    def test_the_same_bytes_are_scanned_once_on_the_machine_whichever_checkout_asks(self):
        log = (LINE * 3).encode()
        sha = sync.sha256(log)
        first = self.scans()
        found = first.hits("s1", sha, log)
        self.assertEqual(sum(n for _, n in found["review"]["public-ip"].values()), 3)
        first.save()
        # Another checkout's `check` used none of it, and its save drops what it did not use.
        other = self.scans()
        other.used.clear()
        other.entries.clear()
        other.save()
        r = MadeUp()
        seen = self.counted(r)
        again = self.scans(r)
        self.assertEqual(again.entries, {})
        self.assertEqual((again.hits("s1", sha, log)["review"], seen), (found["review"], []))
        # The session went on: only what follows the longest log scanned before is read, wherever that was scanned.
        longer = log + LINE.encode()
        r = MadeUp()
        seen = self.counted(r)
        more = self.scans(r).hits("s1", sync.sha256(longer), longer)
        self.assertEqual((seen, sum(n for _, n in more["review"]["public-ip"].values())), ([LINE], 4))
        # A full audit trusts none of it, and what it finds replaces what was kept.
        r = MadeUp()
        seen = self.counted(r)
        self.scans(r, trusted=False).hits("s1", sha, log)
        self.assertEqual(seen, [log.decode()])
        # A file of the session that is not a log is another exposure, by its own content.
        r = MadeUp()
        seen = self.counted(r)
        self.scans(r).hits(None, sha, log)
        self.assertEqual(len(seen), 1)
        # A result that only a checkout's own file holds (from before there was a store, or after the store was emptied)
        # is given to the store when that checkout saves, so that the next asker, whoever it is, finds it there.
        holder = self.scans()
        holder.hits("s1", sha, log)
        holder.store.forget()
        r = MadeUp()
        seen = self.counted(r)
        kept = self.scans(r)
        kept.entries.update(holder.entries)  # as read from this checkout's file
        self.assertEqual((kept.hits("s1", sha, log)["review"], seen, kept.store.count()), (found["review"], [], 0))
        kept.save()
        self.assertEqual((kept.store.count(), kept.complete_store()), (1, 0))  # given once
        r = MadeUp()
        seen = self.counted(r)
        elsewhere = self.scans(r)
        elsewhere.entries.clear()
        self.assertEqual((elsewhere.hits("s1", sha, log)["review"], seen), (found["review"], []))

    def test_a_decision_is_read_when_it_is_asked_for_and_a_change_of_rules_or_literals_finds_nothing_stale(self):
        log = LINE.encode()
        sha, fid = sync.sha256(log), sync.finding_id("public-ip", IP)
        self.scans().hits("s1", sha, log)
        # Approved since: the same kept result, no scan, and nothing to warn of.
        approved = MadeUp({fid: {}})
        seen = self.counted(approved)
        found = self.scans(approved).hits("s1", sha, log)
        self.assertEqual((approved.cached_review(found), seen), ([], []))
        self.assertEqual(detections.open_ids(found["review"], approved.reviewed), {})
        # The approval is withdrawn: what it waived is raised again from the same result. Nothing kept said "allowed".
        plain = MadeUp()
        seen = self.counted(plain)
        found = self.scans(plain).hits("s1", sha, log)
        self.assertEqual((plain.cached_review(found), seen), ([f"public-ip ×1: {sync._mask(IP)}"], []))
        self.assertEqual(list(detections.open_ids(found["review"], plain.reviewed)["public-ip"]), [fid])
        # A literal is added to this machine's set: every earlier result is of another version, and is not found.
        wider = MadeUp(pairs=[*PAIRS, ("quuxcorp", "org", re.I, "org")])
        seen = self.counted(wider)
        self.scans(wider).hits("s1", sha, log)
        self.assertEqual(seen, [LINE])
        # So is every result when the rules change, though the literals are the same.
        changed = MadeUp()
        seen = self.counted(changed)
        with mock.patch.object(redactor, "CACHE_VERSION", redactor.CACHE_VERSION + 1):
            self.scans(changed).hits("s1", sha, log)
        self.assertEqual(seen, [LINE])

    def test_the_store_holds_no_value_and_the_literal_version_says_nothing_of_the_literals(self):
        log = (LINE + '{"where":"/ho' + 'me/' + USER + '/x on zorbhost"}\n').encode()
        scans = self.scans()
        found = scans.hits("s1", sync.sha256(log), log)
        self.assertTrue(found["leaks"] and found["review"])
        kept = b"".join(p.read_bytes() for p in self.state.iterdir() if p.name.startswith(detections.NAME))
        for value in (IP, USER, "zorbhost"):
            self.assertNotIn(value.encode(), kept)
        scanner, literals = detections.versions(MadeUp(), self.state)
        self.assertEqual((scanner, literals), detections.versions(MadeUp(), self.state))
        self.assertNotEqual(literals, detections.versions(MadeUp(pairs=PAIRS[:1]), self.state)[1])
        self.assertEqual(scanner, detections.versions(MadeUp(pairs=PAIRS[:1]), self.state)[0])  # the rules are the same
        # Under another machine's key the same literals have another version: the version cannot be tried against guesses.
        elsewhere = Path(self.tmp.name) / "another-machine"
        self.assertNotEqual(literals, detections.versions(MadeUp(), elsewhere)[1])
        self.assertEqual(stat.S_IMODE((self.state / detections.KEY).stat().st_mode), 0o600)


if __name__ == "__main__":
    unittest.main()
