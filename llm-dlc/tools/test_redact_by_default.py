#!/usr/bin/env python3
"""Tests for redaction by default (policy 10): a value of a review kind becomes a marker where a log is made, the
marker names it by a keyed id, an approval puts it back, and the allow list is named under the key.
Run: python3 llm-dlc/tools/test_redact_by_default.py
Every value here is made up, and split in the source so that this file's own transcript raises no finding."""
import contextlib
import hashlib
import hmac
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import redaction_rules
import redactor
import trace_cut
from factory.older import sync
from redaction_rules import finding_id, marker, markers_in, unkeyed_id

# No test reaches R2: the real token file, if this machine has one, is never read.
sync.R2_CREDENTIALS = Path(tempfile.gettempdir()) / "llm-traces-tests-no-r2-credentials"

KEY = hashlib.sha256(b"a made-up key for these tests").digest()
OTHER_KEY = hashlib.sha256(b"another made-up key").digest()
NET = "203.0." + "113."                      # a documentation range: no address in it is anyone's
IP, IP2 = NET + "77", NET + "78"
V6 = "2001:" + "4860:4860:0:0:0:0:8888"
MAC = "3c:" + "5a:b4:12:9f:e0"
HOME = "/ho" + "me/" + "alpha"
COOKIE = "Coo" + "kie: sid=" + "abcdefgh12"
TOKEN = "Ab3" + "xY9kLmN0pQ" * 4
EACH = {"public-ip": IP, "ipv6": V6, "mac-address": MAC, "other-home-dir": HOME, "auth-header": COOKIE, "long-token": TOKEN}
USER = "qzuser"
SECRET = "made" + "up" + "-local-" + "value-0002"
PAIRS = [(SECRET, "[REDACTED:local-secret]", 0, "local-secret")]

_STATE = None


def setUpModule():
    """No test reads or writes this machine's state: the key of the finding ids and the record of a person's
    decisions are there."""
    global _STATE
    _STATE = tempfile.TemporaryDirectory(prefix="llm-traces-tests-state-")
    sync.STATE = Path(_STATE.name)
    sync.FINDINGS_CACHE = sync.STATE / "finding-values.json"
    sync._FINDING_KEYS.clear()


def tearDownModule():
    _STATE.cleanup()


def rules(approved=(), reviewed=(), key=KEY):
    return redaction_rules.Rules(PAIRS, USER, (key.hex(), [list(pair) for pair in approved], list(reviewed)))


def line(**fields):
    return json.dumps(fields) + "\n"


class OneLine(unittest.TestCase):
    """A JSON line is one line to the redactor and to the scan, whatever its strings hold (VF-115). JSON lets three
    characters stand unescaped at which str.splitlines cuts: neither part would be JSON, and a value after an escaped
    line break is then not found."""
    SEPARATORS = ("\u2028", "\u2029", "\u0085")
    AWS = "AK" + "IA" + "Q7ZP" * 4
    API = "s" + "k-" + "Zq81" * 8

    def said(self, text):
        return trace_cut.serialize({"type": "user", "message": {"role": "user", "content": text}})

    def test_a_value_after_a_separator_and_a_line_break_is_redacted_and_reported(self):
        policy = redactor.Redactor((PAIRS, USER), {}, (KEY.hex(), [], []))
        for separator in self.SEPARATORS:
            for value in (self.AWS, self.API, IP, MAC, SECRET):
                with self.subTest(separator=ascii(separator), value=value[:4]):
                    log = self.said(f"first{separator} words\n{value}\nlast")
                    self.assertIn(value, log)
                    self.assertTrue([hits for hits in policy.raw_hits(log) if hits])
                    sealed = policy(log)
                    self.assertNotIn(value.encode(), sealed)
                    self.assertEqual(sealed.count(b"\n"), 1)
                    self.assertEqual(json.loads(sealed)["message"]["content"].partition(" words")[0], f"first{separator}")
                    self.assertEqual((policy(sealed.decode()), policy.leaks(sealed.decode()), policy.review(sealed.decode())), (sealed, [], []))

    def test_text_that_is_not_json_is_cut_as_before(self):
        for text in ("", "\n", "a", "a\n", "a\n\nb\n", "a\r\nb\r\n", "a\u2028b\n", "a\u0085\n", "a\x0cb\x85", "\u2028\n\n\u2029", "a\rb\n\r\nc"):
            with self.subTest(ascii(text)):
                self.assertEqual(redaction_rules.log_lines(text), text.splitlines())
        whole = self.said("a\u2028b")
        self.assertEqual(redaction_rules.log_lines("x\u2029y\n" + whole + whole.rstrip("\n")), ["x", "y"] + [whole.rstrip("\n")] * 2)

    def test_half_a_character_does_not_stop_the_sealing(self):
        half = "\ud83d"  # what is left of an emoji that a client cut in two
        for log in (self.said(f"cut {half} {IP}\n{self.AWS}"), json.dumps({"content": f"{half} {IP}\n{self.AWS}"}) + "\n"):
            sealed = rules()(log)
            self.assertEqual((sealed.decode().count("?"), IP.encode() in sealed, self.AWS.encode() in sealed), (1, False, False))
            self.assertEqual(rules()(sealed.decode()), sealed)

    def test_an_address_after_a_switch_is_redacted_the_same_way_twice(self):
        address = "qz" + "alpha" + "@" + "qzmail" + ".org"
        for text in (f"sort -u /tmp/{address}", f"cmd -u ,{address}"):
            once = rules().string(text)
            self.assertEqual((rules().string(once), redaction_rules.Rules(PAIRS, USER).hits_of_line(once)[0], address in once), (once, [], False))
        for text in ("curl -u name:" + "pass" + "word1 x", f"curl -u {address}:" + "pass" + "word1 x"):
            self.assertEqual(rules().string(text), "curl -u [REDACTED:curl-user] x")
        # Another rule can have put its marker into the user's name first. The password behind it goes all the same.
        word = "pass" + "word1"
        for user in ("x-" + self.AWS, self.AWS, "x[REDACTED:masked]", "[REDACTED:masked]", "[REDACTED:public-ip#0123456789abcdef]", "a[REDACTED:x]b[REDACTED:y]"):
            for switch in ("-u ", "--user=", "-u=", "--user "):
                once = rules().string(f"curl {switch}{user}:{word} x")
                self.assertEqual(once, f"curl {switch}[REDACTED:curl-user] x")
                self.assertEqual(rules().string(once), once)


class Markers(unittest.TestCase):
    def test_configured_home_and_dashed_project_end_at_the_username(self):
        user = "or" + "chid"
        home = "/ho" + "me/" + user
        dashed = home.replace("/", "-")
        pairs = [(home, "~", 0, "home"), (dashed, "-home-user", 0, "home")]
        policy = sync.redactor.Redactor((pairs, user), {}, (KEY.hex(), [], []))
        self.assertEqual([policy.string(p) for p in (home, home + "/src", dashed, dashed + "-src")],
                         ["~", "~/src", "-home-user", "-home-user-src"])
        for suffix in ("ette", "-other", ".other", "_other", "2"):
            sibling = home + suffix
            self.assertEqual(set(policy.leaks(sibling)) & {"home", "username"}, set())
            self.assertIn("other-home-dir", policy.raw_hits(sibling)[1])
            self.assertTrue(policy.string(sibling).startswith("[REDACTED:other-home-dir#"))
        self.assertEqual(policy.string(dashed + "ette-src"), dashed + "ette-src")

    """Where a log is made, a value of a review kind becomes a marker: the log then holds nothing left to review."""

    def test_a_value_of_each_review_kind_becomes_its_marker_and_nothing_is_left_to_review(self):
        self.assertEqual(set(EACH), set(redaction_rules.REVIEW_KINDS))
        r, plain = rules(), redaction_rules.Rules(PAIRS, USER)
        for kind, value in EACH.items():
            text = line(text=f"before {value} after", n=1)
            self.assertIn(kind, [k for k, _ in plain.hits_of_line(text)[1]], kind)  # what a log held until policy 10
            self.assertIn(value, plain(text).decode(), kind)  # and it stood there as found
            out = r(text).decode()
            self.assertNotIn(value, out, kind)
            self.assertIn(marker(kind, finding_id(kind, value, KEY)), out, kind)
            self.assertEqual(plain.hits_of_text(out), ({}, {}), kind)
            self.assertEqual(r.marked[finding_id(kind, value, KEY)], (kind, value))

    def test_the_same_value_gives_the_same_marker_and_another_value_another(self):
        out = rules()(line(a=f"{IP} then {IP}", b=[IP, IP2]) + f"a line that is no JSON, with {IP}\n").decode()
        found = markers_in(out.encode())["public-ip"]
        self.assertEqual(dict(found), {finding_id("public-ip", IP, KEY)[:16]: 4, finding_id("public-ip", IP2, KEY)[:16]: 1})

    def test_an_approved_value_stays_as_found_and_a_reviewed_one_too(self):
        text = line(text=f"{IP} and {IP2} under {HOME}")
        out = rules(approved=[("public-ip", IP)], reviewed=[unkeyed_id("other-home-dir", HOME)])(text).decode()
        self.assertIn(IP, out)
        self.assertIn(HOME, out)  # accepted with `review accept` before policy 10, by the plain hash
        self.assertNotIn(IP2, out)
        self.assertEqual(list(markers_in(out.encode())), ["public-ip"])

    def test_text_two_rules_find_is_named_by_the_later_one_and_an_approval_of_the_value_covers_both(self):
        text = line(text=f"nic {MAC}")
        self.assertEqual(sorted(k for k, _ in redaction_rules.Rules(PAIRS, USER).hits_of_line(text)[1]), ["ipv6", "mac-address"])
        self.assertEqual(dict(markers_in(rules()(text))), {"mac-address": {finding_id("mac-address", MAC, KEY)[:16]: 1}})
        self.assertIn(MAC, rules(approved=[("mac-address", MAC)])(text).decode())  # not marked as the IPv6 address it also is

    def test_what_the_redactor_removes_is_removed_as_before_and_names_no_value(self):
        text = line(text=f"key {SECRET} to someone" + "@" + "corp.test")
        self.assertEqual(rules()(text), redaction_rules.Rules(PAIRS, USER)(text))
        self.assertEqual(markers_in(rules()(text)), {})
        self.assertEqual(finding_id("local-secret", SECRET, KEY), unkeyed_id("local-secret", SECRET))  # no key for these kinds

    def test_a_value_between_colour_codes_is_marked_where_the_scan_finds_it(self):
        text = line(text=f"\x1b[31m{IP}\x1b[0m and 203.0.\x1b[1m113.\x1b[0m78 end")
        r, plain = rules(), redaction_rules.Rules(PAIRS, USER)
        self.assertEqual(len(plain.hits_of_line(text)[1]), 2)  # the scan reads the string without its codes
        out = r(text)
        self.assertEqual(plain.hits_of_text(out.decode()), ({}, {}))
        self.assertEqual(sum(markers_in(out)["public-ip"].values()), 2)
        self.assertIn("\\u001b[31m[REDACTED:public-ip#", out.decode())  # a code before a value stays where it was

    def test_a_marked_log_is_one_the_rules_leave_as_it_is(self):
        text = "".join(line(text=t) for t in (
            f"http://{IP}:8080/path", f"ssh://{IP}:22@host", f"?sig={NET}7&next=1", f"-u {IP}:x", f"tok" + f"en={NET}9",
            f"pass" + f"word: {HOME}", f"{TOKEN} {MAC} {V6}", f"{COOKIE}; path=/", f"key {SECRET} at {IP}"))
        r = rules()
        out = r(text)
        self.assertEqual(r(out.decode()), out)
        self.assertEqual(redaction_rules.Rules(PAIRS, USER).hits_of_text(out.decode()), ({}, {}))
        for value in (IP, HOME, TOKEN, MAC, V6, SECRET):
            self.assertNotIn(value, out.decode())

    def test_a_version_number_and_a_reserved_address_are_no_findings_and_stay(self):
        text = line(text="openjdk version \"17.0.9.1\" on 10." + "0.0.7 and 127.0." + "0.1")
        self.assertEqual(rules()(text), redaction_rules.Rules(PAIRS, USER)(text))

    def test_a_string_redacted_alone_is_marked_too(self):
        self.assertEqual(rules().string(f"at {IP}"), "at " + marker("public-ip", finding_id("public-ip", IP, KEY)))

    def test_what_a_value_is_only_the_start_of_goes_with_it(self):
        """The rules name the least that makes a finding. Nobody reads the words around it any more, so they go too:
        the rest of a header, the dotted tail of a token, what is left of a value that overlapped another."""
        rest, r, plain = redaction_rules.REST, rules(), redaction_rules.Rules(PAIRS, USER)
        tail, more = "sess" + "ion=s3cr3t" + "value99", "0f" * 16
        cases = {
            "a header to the end of its line": (f"{COOKIE}; {tail}\nnext line", [tail], ["\nnext line"]),
            "a header in quotes to the closing quote": (f"curl -H \"{COOKIE}; {tail}\" https://example.test/x", [tail], ["\" https://example.test/x"]),
            "a token over its dotted parts": (f"{TOKEN}.{more}.part3 and on", [more, "part3"], [" and on"]),
            "what is left of a token a path ran into": (f"{HOME}.{TOKEN[:3]}+{TOKEN[3:39]} end", [TOKEN[3:39]], [" end"]),
            "the digits of an address a token ran into": (f"{TOKEN}{IP} end", [IP[3:]], [" end"]),
        }
        for name, (text, gone, kept) in cases.items():
            out = json.loads(r(line(text=text)))["text"]
            self.assertIn(rest, out, name)
            for part in gone:
                self.assertNotIn(part, out, name)
            for part in kept:
                self.assertIn(part, out, name)
            self.assertEqual(plain.hits_of_text(json.dumps({"text": out})), ({}, {}), name)
            self.assertEqual(r.string(out), out, name)  # and it is text the rules leave as it is
        # A value with nothing beside it has no such marker, and an approved header stays whole, as it did before policy 10.
        self.assertNotIn(rest, r(line(text=f"at {IP}, {COOKIE}")).decode())
        self.assertIn(f"{COOKIE}; {tail}", rules(approved=[("auth-header", COOKIE + ";")])(line(text=f"{COOKIE}; {tail}")).decode())

    def test_values_that_follow_one_another_with_nothing_between_are_all_marked(self):
        """Each is a finding only once the one before it is a marker: the marking goes on until nothing changes."""
        r, plain = rules(), redaction_rules.Rules(PAIRS, USER)
        text = line(text="".join(f"{HOME}{n}" for n in range(9)), other=IP + "".join(f"{HOME}{n}" for n in range(6)))
        out = r(text)
        self.assertEqual(plain.hits_of_text(out.decode()), ({}, {}))
        self.assertEqual(sum(markers_in(out)["other-home-dir"].values()), 15)
        self.assertEqual(r(out.decode()), out)

    def test_many_coloured_values_in_one_string_are_placed_in_one_pass_over_its_codes(self):
        """Where a marker goes in a string with colour codes is looked up, not walked to from the start for each value:
        20,000 coloured values took over ten seconds, and take a fraction of one."""
        r = rules(approved=[("public-ip", IP2)])
        text = "".join(f"\x1b[3{n % 8}m{NET}{n % 200 + 1}\x1b[0m " for n in range(20000))
        with mock.patch.object(redaction_rules.bisect, "bisect_right", wraps=redaction_rules.bisect.bisect_right) as looked_up:
            out = r._mark_once(text, r._markers_of(None))
        self.assertEqual(looked_up.call_count, 3 * out.count("[REDACTED:public-ip#"))  # a value's first and last character, and its reach
        self.assertEqual(out.count("[REDACTED:public-ip#") + out.count(IP2), 20000)
        self.assertEqual(redaction_rules.ANSI_RE.sub("", out).count(" "), 20000)

    def test_a_pool_worker_marks_as_the_process_does_and_says_what_it_marked(self):
        marking = (KEY.hex(), [["public-ip", IP2]], [])
        made = redactor.Redactor((PAIRS, USER), {}, marking)
        redactor._worker_init((PAIRS, USER), made.fingerprint(), marking)
        try:
            lines = [json.dumps({"text": f"{IP} {IP2}"}), "", json.dumps({"text": HOME})]
            (data, marked, marks), _cpu = redactor._worker_redact(lines)
        finally:
            redactor._worker = None
        self.assertEqual(data, b"".join(made(text) if text else b"\n" for text in lines))
        self.assertEqual((marked, marks), (made.marked, 2))


class KeyedIds(unittest.TestCase):
    """A marker and an allow-list entry name a value by an id nobody can match to a value without the key."""

    def test_an_ipv4_marker_cannot_be_matched_by_enumerating_addresses_without_the_key(self):
        out = rules()(line(text=f"host {IP}"))
        (mid, _), = markers_in(out)["public-ip"].items()
        candidates = [f"{NET}{n}" for n in range(256)]
        # The id of before policy 10 gives the address to anyone who tries the 256 of the range (or all four billion):
        self.assertEqual([c for c in candidates if unkeyed_id("public-ip", c) == unkeyed_id("public-ip", IP)], [IP])
        # the marker's does not: by the plain hash, under another key, or under no key at all.
        tried = lambda make: [c for c in candidates if make(c)[:16] == mid]
        self.assertEqual(tried(lambda c: unkeyed_id("public-ip", c)), [])
        self.assertEqual(tried(lambda c: finding_id("public-ip", c, OTHER_KEY)), [])
        self.assertEqual(tried(lambda c: hashlib.sha256(c.encode()).hexdigest()), [])
        self.assertEqual(tried(lambda c: finding_id("public-ip", c, KEY)), [IP])  # with the key, it is the address's own
        self.assertEqual(finding_id("public-ip", IP, KEY), hmac.new(KEY, f"public-ip\0{IP}".encode(), hashlib.sha256).hexdigest()[:32])

    def test_the_key_is_made_once_private_to_its_owner_and_is_one_of_this_machines_secrets(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(sync, "STATE", Path(tmp)):
            key = sync.finding_key()
            path = Path(tmp) / sync.FINDING_KEY
            self.assertEqual((len(key), path.stat().st_mode & 0o777), (32, 0o600))
            sync._FINDING_KEYS.clear()
            self.assertEqual(sync.finding_key(), key)  # read again, not made again
            self.assertIn((key.hex(), "[REDACTED:local-secret]", 0, "local-secret"), sync.personal_literals()[0])
            self.assertNotIn(key.hex(), sync.Redactor()(line(text="the key is " + key.hex())).decode())
            self.assertNotIn(key.hex(), sync.finding_key_id())
            sync._FINDING_KEYS.clear()

    def test_a_key_another_command_made_first_is_the_key_and_a_file_that_holds_none_is_not_written_over(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(sync, "STATE", Path(tmp)):
            path = Path(tmp) / sync.FINDING_KEY
            real = sync._read_finding_key
            with mock.patch.object(sync, "_read_finding_key", side_effect=lambda p: (
                    None if not path.exists() else real(p),                      # this command saw no key,
                    path.exists() or path.write_text(OTHER_KEY.hex() + "\n"))[0]):  # and another made one meanwhile
                sync._FINDING_KEYS.clear()
                self.assertEqual(sync.finding_key(), OTHER_KEY)
            sync._FINDING_KEYS.clear()
            path.write_text("not a key\n")
            with mock.patch.object(sync, "log") as said:
                made = sync.finding_key()
            self.assertEqual((len(made), path.read_text()), (32, "not a key\n"))  # a key of this process's own, and said
            said.assert_called_once()
            sync._FINDING_KEYS.clear()


class SealedAgain(unittest.TestCase):
    """A finished log is brought to the decisions in force line by line."""

    TEXT = line(n=1, text=f"{IP} then {IP2}") + line(n=2, text="nothing to see") + '{"n": 3,   "spaced": "as it came"}\n' \
        + f"no JSON, {IP}\n" + line(n=4, text=f"{HOME}/notes")

    def test_an_approval_puts_the_value_back_and_gives_the_log_made_under_it(self):
        sealed = rules()(self.TEXT)
        self.assertNotIn(IP.encode(), sealed)
        approving = rules(approved=[("public-ip", IP)])
        again, restored, marked = approving.resealed(sealed)
        self.assertEqual((restored, marked), (2, 0))
        self.assertEqual(again, approving(self.TEXT))  # what sealing under the approval gives
        self.assertIn(IP.encode(), again)
        self.assertNotIn(IP2.encode(), again)
        self.assertEqual(approving.resealed(again), (again, 0, 0))

    def test_a_log_of_before_policy_10_is_marked_and_a_line_nothing_touches_keeps_its_bytes(self):
        old = redaction_rules.Rules(PAIRS, USER)(self.TEXT).replace(b'{"n":2,', b'{"n": 2,   ')  # a line not as json.dumps writes it
        r = rules(approved=[("public-ip", IP2)])
        again, restored, marked = r.resealed(old)
        self.assertEqual((restored, marked), (0, 3))
        self.assertIn(b'{"n": 2,   "text":"nothing to see"}\n', again)
        self.assertEqual(redaction_rules.Rules(PAIRS, USER).hits_of_text(again.decode())[1], {"public-ip": {IP2: 1}})
        self.assertEqual(r.marked[finding_id("public-ip", IP, KEY)], ("public-ip", IP))

    def test_an_approval_puts_a_value_back_whichever_kind_its_marker_names(self):
        sealed = rules()(line(text=f"nic {MAC}"))
        self.assertEqual(list(markers_in(sealed)), ["mac-address"])
        approving = rules(approved=[("ipv6", MAC)])  # the list takes it as that kind too: the rules find it as both
        again, restored, _ = approving.resealed(sealed)
        self.assertEqual((restored, again), (1, approving(line(text=f"nic {MAC}"))))
        self.assertIn(MAC.encode(), again)

    def test_asked_to_put_nothing_back_it_marks_what_stands_and_leaves_the_markers(self):
        old = rules(approved=[("public-ip", IP2)])(line(text=f"at {IP}")) + redaction_rules.Rules(PAIRS, USER)(line(text=f"and {HOME}"))
        r = rules(approved=[("public-ip", IP)])
        again, restored, marked = r.resealed(old, restore=False)
        self.assertEqual((restored, marked), (0, 1))
        self.assertNotIn(IP.encode(), again)  # approved since, and not put back: its marker stays
        self.assertNotIn(HOME.encode(), again)
        self.assertEqual(r.resealed(old)[1:], (1, 1))

    def test_a_marker_made_under_another_key_is_never_put_back(self):
        sealed = rules(key=OTHER_KEY)(self.TEXT)
        self.assertEqual(rules(approved=[("public-ip", IP)]).resealed(sealed), (sealed, 0, 0))

    def test_rules_without_a_key_seal_nothing_again(self):
        sealed = rules()(self.TEXT)
        self.assertEqual(redaction_rules.Rules(PAIRS, USER).resealed(sealed), (sealed, 0, 0))


class Scans(unittest.TestCase):
    """What a scan keeps of a marked log, and what a decision makes of it."""

    def redactor(self, approved=()):
        r = redactor.Redactor((PAIRS, USER), {}, (KEY.hex(), [list(p) for p in approved], []))
        r.reviewed = {finding_id(kind, value, KEY): {} for kind, value in approved}
        return r

    def test_a_scan_counts_markers_by_kind_and_a_longer_log_goes_on_from_the_shorter(self):
        r = self.redactor()
        first = r(line(text=f"{IP} {HOME}"))
        longer = first + r(line(text=f"{IP} {IP2}"))
        scans = redactor.ScanCache(r, None)
        scans.hits("s1", redactor.sha256(first), first)
        with mock.patch.object(redactor, "markers_in", wraps=redactor.markers_in) as counted:
            found = scans.hits("s1", redactor.sha256(longer), longer)
        counted.assert_called_once_with(longer[len(first):])
        ip, ip2 = (finding_id("public-ip", v, KEY)[:16] for v in (IP, IP2))
        self.assertEqual(found["marked"], {"public-ip": {ip: 2, ip2: 1}, "other-home-dir": {finding_id("other-home-dir", HOME, KEY)[:16]: 1}})
        self.assertEqual((found["leaks"], found["review"]), ({}, {}))
        self.assertEqual(r.marked_ids(found), ({("public-ip", ip), ("public-ip", ip2), ("other-home-dir", found["marked"]["other-home-dir"].popitem()[0])}, set()))

    def test_an_approval_makes_a_marker_one_to_put_back_and_sealing_again_is_then_due(self):
        sealed = self.redactor()(line(text=f"{IP} {IP2}"))
        found = redactor.ScanCache(self.redactor(), None).hits("s1", redactor.sha256(sealed), sealed)
        self.assertFalse(self.redactor().reseals(found))
        approving = self.redactor([("public-ip", IP)])
        waiting, back = approving.marked_ids(found)
        self.assertEqual((len(waiting), back), (1, {("public-ip", finding_id("public-ip", IP, KEY)[:16])}))
        self.assertTrue(approving.reseals(found))

    def test_a_log_of_before_policy_10_is_due_until_its_values_are_approved(self):
        old = redaction_rules.Rules(PAIRS, USER)(line(text=f"at {IP}"))
        r = self.redactor()
        found = redactor.ScanCache(r, None).hits("s1", redactor.sha256(old), old)
        self.assertEqual(r.open_review_ids(found), {("public-ip", finding_id("public-ip", IP, KEY))})
        self.assertTrue(r.reseals(found))
        self.assertFalse(self.redactor([("public-ip", IP)]).reseals(found))


class Decided(unittest.TestCase):
    """A reader that has only a scan's ids gives the answer sealing gives from the value: a value a decision leaves in a
    log is no open finding, and no reason to seal the log again."""

    def test_a_value_a_decision_leaves_as_found_is_not_open_to_a_reader_of_the_scan(self):
        accepted = unkeyed_id("other-home-dir", HOME)  # with `review accept`, before policy 10: named by the plain hash
        r = redactor.Redactor((PAIRS, USER), {accepted: {}, finding_id("mac-address", MAC, KEY): {}},
                              (KEY.hex(), [["mac-address", MAC]], [accepted]))
        old = redaction_rules.Rules(PAIRS, USER)(line(text=f"nic {MAC} under {HOME}"))
        self.assertEqual(r(line(text=f"nic {MAC} under {HOME}")), old)  # sealing leaves both, as before
        found = redactor.ScanCache(r, None).hits("s1", redactor.sha256(old), old)
        self.assertEqual(sorted(found["review"]), ["ipv6", "mac-address", "other-home-dir"])  # the scan finds the MAC as both
        self.assertEqual(found["plain"][finding_id("other-home-dir", HOME, KEY)], accepted)
        self.assertEqual((r.open_review_ids(found), r.reseals(found), r.cached_review(found)), (set(), False, []))
        self.assertEqual(r.review_hits(old.decode()), {})
        self.assertEqual(r.resealed(old), (old, 0, 0))
        # Without the decisions, each is open and the log is due.
        bare = redactor.Redactor((PAIRS, USER), {}, (KEY.hex(), [], []))
        self.assertEqual((len(bare.open_review_ids(found)), bare.reseals(found)), (3, True))


class AllowList(unittest.TestCase):
    """The allow list under keyed ids: proposals that reveal nothing, entries of before that still count, and the
    command that re-keys it, on copies."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.patches = [mock.patch.object(sync, "REPO", root), mock.patch.object(sync, "ALLOWLIST", root / "allowlist.json"),
                        mock.patch.object(sync, "REVIEWED", root / "reviewed-findings.json"),
                        mock.patch.object(sync, "STATE", root / "state"),
                        mock.patch.object(sync, "FINDINGS_CACHE", root / "state" / "finding-values.json"),
                        mock.patch.object(sync, "has_jj", return_value=False),
                        mock.patch.object(sync, "personal_literals", return_value=(PAIRS, USER))]
        for p in self.patches:
            p.start()
        sync._FINDING_KEYS.clear()
        self.key = sync.finding_key()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        sync._FINDING_KEYS.clear()
        self.tmp.cleanup()

    def approved(self, kind, value, fid=None, **more):
        return fid or unkeyed_id(kind, value), {"kind": kind, "masked": sync._mask(value), "status": "approved", "reason": "made up",
                                                "proposed_by": "agent", "proposed_on": "2026-11-21", "value": value,
                                                "authorized_by": "A Person", "approved_on": "2026-11-21", **more}

    def proposed(self, kind, value):
        return unkeyed_id(kind, value), {"kind": kind, "masked": sync._mask(value), "status": "proposed", "reason": "made up",
                                         "proposed_by": "agent", "proposed_on": "2026-12-04"}

    def write(self, *entries, path=None):
        (path or sync.ALLOWLIST).write_text(json.dumps({"schema": sync.ALLOWLIST_SCHEMA, "entries": dict(entries)}, indent=2) + "\n")

    def run_allow(self, *args, agent=True):
        out, err = io.StringIO(), io.StringIO()
        env = {"CLAUDECODE": "1"} if agent else {}
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), mock.patch.dict(os.environ, env):
            if not agent:
                for mark in ("CLAUDECODE", "CODEX_THREAD_ID", "CODEX_SESSION_ID", "ANTIGRAVITY_AGENT", "ANTIGRAVITY_CONVERSATION_ID"):
                    os.environ.pop(mark, None)
            code = sync.cmd_allow(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_an_entry_named_before_policy_10_still_approves_its_value_and_is_a_note(self):
        self.write(self.approved("public-ip", IP))
        with mock.patch.object(sync, "unrecorded_decisions", return_value={}):
            r = sync.Redactor()
            errors, notes = sync.allowlist_problems(r)
        self.assertEqual(errors, [])
        self.assertEqual(len(notes), 1)
        self.assertIn("allow rekey", notes[0])
        out = r(line(text=f"{IP} {IP2}")).decode()
        self.assertIn(IP, out)
        self.assertNotIn(IP2, out)
        self.assertIn(sync.finding_id("public-ip", IP), r.reviewed)  # a finding of it is left out under this machine's id

    def test_a_list_with_approvals_from_two_machines_is_in_order_on_both(self):
        """An approved entry counts by its value. One named under another machine's key is a note, whatever the list
        says of its ids: it was an error unless the whole list was named under that key."""
        elsewhere = self.approved("public-ip", IP, fid=finding_id("public-ip", IP, OTHER_KEY))
        here = self.approved("other-home-dir", HOME, fid=sync.finding_id("other-home-dir", HOME))
        for ids in ({}, {"ids": {"scheme": "hmac-sha256", "key": sync.finding_key_id()}},
                    {"ids": {"scheme": "hmac-sha256", "key": sync.finding_key_id(OTHER_KEY)}}):
            sync.ALLOWLIST.write_text(json.dumps({"schema": sync.ALLOWLIST_SCHEMA, **ids, "entries": dict([elsewhere, here])}))
            with mock.patch.object(sync, "unrecorded_decisions", return_value={}):
                errors, notes = sync.allowlist_problems(sync.Redactor())
                self.assertEqual((errors, len(notes)), ([], 1), ids)
                self.assertIn("another machine's key", notes[0])
                self.assertIn(IP, sync.Redactor()(line(text=IP)).decode())  # the value is approved here all the same
        # What an entry may not be is still an error: a value the rules do not find as its kind.
        self.write(self.approved("public-ip", "not an address", fid="0" * 32))
        with mock.patch.object(sync, "unrecorded_decisions", return_value={}):
            self.assertIn("the rules do not find it as public-ip", sync.allowlist_problems(sync.Redactor())[0][0])

    def approve(self, *args):
        with mock.patch.object(sync, "person_at_terminal", return_value=True), mock.patch("builtins.input", return_value=sync.CONFIRMATION), \
                mock.patch.object(sync, "unrecorded_decisions", return_value={}):
            return self.run_allow("approve", *args, "--no-commit", agent=False)

    def test_a_proposal_made_before_policy_10_is_approved_and_named_under_the_key(self):
        old = self.proposed("public-ip", IP2)  # named by the plain hash, with a mask, as every proposal was
        self.write(old)
        sync.remember_findings({old[0]: {"level": "warn", "kind": "public-ip", "value": IP2, "count": 1, "where": {"s1"}}})
        code, out, err = self.approve()
        self.assertEqual((code, err), (0, ""), out)
        entries = json.loads(sync.ALLOWLIST.read_text())["entries"]
        keyed = sync.finding_id("public-ip", IP2)
        self.assertEqual(list(entries), [keyed])
        self.assertEqual((entries[keyed]["status"], entries[keyed]["value"], "masked" in entries[keyed]), ("approved", IP2, False))
        recorded = json.loads((sync.STATE / "person-decisions.json").read_text())[sync.ALLOWLIST.name]
        self.assertEqual(recorded, {keyed: sync._decision_digest(entries[keyed])})
        self.assertIn(IP2, sync.Redactor()(line(text=IP2)).decode())

    def test_no_entry_is_named_under_a_key_that_ends_with_the_command(self):
        """The key file holds no key: the command marks under a key of its own (what it marks stays marked), and names
        nothing in the allow list under it."""
        copy = Path(self.tmp.name) / "copy.json"
        self.write(self.approved("public-ip", IP), path=copy)
        before = copy.read_text()
        r = sync.Redactor()
        r(line(text=f"at {IP2}"))
        sync.remember_marked(r, "session-1")
        fid = sync.finding_id("public-ip", IP2)
        (sync.STATE / sync.FINDING_KEY).write_text("not a key\n")
        sync._FINDING_KEYS.clear()
        with mock.patch.object(sync, "log"):
            self.assertFalse(sync.finding_key_kept())
            self.assertNotIn(IP.encode(), sync.Redactor()(line(text=IP)))  # a log is still marked
            code, _, err = self.run_allow("rekey", "--copy", str(copy))
            self.assertEqual((code, copy.read_text()), (1, before))
            self.assertIn("nothing was written", err)
            code, _, err = self.run_allow("propose", fid[:16], "--reason", "made up", "--no-commit")
            self.assertEqual((code, sync.ALLOWLIST.exists()), (1, False))
            self.assertEqual(self.approve()[0], 1)
        sync._FINDING_KEYS.clear()
        sync._OWN_KEYS.clear()

    def test_rekeying_says_what_became_of_an_entry_it_left_out(self):
        approved = self.approved("public-ip", IP)                                      # by the plain hash
        same = (sync.finding_id("public-ip", IP), self.proposed("public-ip", IP)[1])   # a proposal of that value, already under the key
        first, second = self.proposed("other-home-dir", HOME), (sync.finding_id("other-home-dir", HOME), self.proposed("other-home-dir", HOME)[1])
        held = {first[0]: {"level": "warn", "kind": "other-home-dir", "value": HOME, "count": 1, "where": ["s1"]},
                second[0]: {"level": "redacted", "kind": "other-home-dir", "value": HOME, "count": 0, "where": ["s1"]}}
        new, report = sync.rekeyed(dict([approved, same, first, second]), held)
        self.assertEqual((report["not_held"], sorted(report["merged"])), ([], sorted([same[0], second[0]])))  # neither "keeps its old name"
        self.assertEqual({fid: e["status"] for fid, e in new.items()},
                         {sync.finding_id("public-ip", IP): "approved", sync.finding_id("other-home-dir", HOME): "proposed"})

    def test_a_proposal_names_its_finding_by_the_keyed_id_and_holds_neither_value_nor_mask(self):
        r = sync.Redactor()
        r(line(text=f"at {IP}"))
        sync.remember_marked(r, "session-1")  # what sealing a log keeps on this machine
        fid = sync.finding_id("public-ip", IP)
        self.assertNotEqual(fid, unkeyed_id("public-ip", IP))
        code, out, _ = self.run_allow("propose", fid[:16], "--reason", "a section number", "--no-commit")
        self.assertEqual(code, 0)
        doc = json.loads(sync.ALLOWLIST.read_text())
        self.assertEqual(doc["entries"], {fid: {"kind": "public-ip", "status": "proposed", "reason": "a section number",
                                                "proposed_by": "agent", "proposed_on": doc["entries"][fid]["proposed_on"]}})
        self.assertNotIn(IP, sync.ALLOWLIST.read_text())
        self.assertNotIn(sync._mask(IP), sync.ALLOWLIST.read_text() + out)
        self.assertIn("Nothing waits", out)
        errors, notes = sync.allowlist_problems(sync.Redactor())
        self.assertEqual((errors, len(notes)), ([], 1))  # a note: `check` no longer warns of a proposal

    def test_rekeying_a_copy_keeps_every_approved_decision_and_says_which_proposals_it_could_not_rename(self):
        watcher = self.approved("long-token", TOKEN, authorized_by="the watcher of run made-up (delegated)", evidence="tracked-file:x")
        held, gone = self.proposed("public-ip", IP2), self.proposed("mac-address", MAC)
        copy = Path(self.tmp.name) / "copy.json"
        self.write(self.approved("public-ip", IP), self.approved("other-home-dir", HOME), watcher, held, gone, path=copy)
        before = json.loads(copy.read_text())["entries"]
        # The private record of what scans found holds the first proposal's value under the id it had then.
        sync.remember_findings({held[0]: {"level": "warn", "kind": "public-ip", "value": IP2, "count": 1, "where": {"s1"}}})
        self.assertEqual(self.run_allow("rekey", "--copy", str(copy), "--dry-run")[0], 0)
        self.assertEqual(json.loads(copy.read_text())["entries"], before)  # a dry run writes nothing
        code, out, _ = self.run_allow("rekey", "--copy", str(copy))
        self.assertEqual(code, 0)
        doc = json.loads(copy.read_text())
        after = doc["entries"]
        self.assertEqual(doc["ids"], {"scheme": "hmac-sha256", "key": sync.finding_key_id()})
        decisions = lambda found: sorted(json.dumps(e, sort_keys=True) for e in found.values() if e["status"] == "approved")
        self.assertEqual(decisions(after), decisions(before))  # the entries themselves, each field as it was
        for kind, value in (("public-ip", IP), ("other-home-dir", HOME), ("long-token", TOKEN)):
            self.assertEqual(after[sync.finding_id(kind, value)]["value"], value)
            self.assertNotIn(unkeyed_id(kind, value), after)
        self.assertEqual(after[sync.finding_id("public-ip", IP2)], {k: v for k, v in held[1].items() if k != "masked"})
        self.assertEqual(after[gone[0]], gone[1])  # its value is held nowhere here: it keeps its name, and is said
        self.assertIn(f"{gone[0][:8]}  mac-address  could not be re-keyed: its value is no longer held", out)
        self.assertIn("0 proposed entries named under this machine's key, 4 already so", self.run_allow("rekey", "--copy", str(copy))[1])
        self.assertEqual(sync.load_findings_cache()[sync.finding_id("public-ip", IP2)]["value"], IP2)  # where `allow approve` reads it
        with mock.patch.object(sync, "ALLOWLIST", copy), mock.patch.object(sync, "unrecorded_decisions", return_value={}):
            self.assertEqual(sync.allowlist_problems(sync.Redactor())[0], [])

    def test_the_list_itself_is_a_persons_to_rekey_and_a_copy_of_it_is_never_the_list(self):
        self.write(self.approved("public-ip", IP))
        before = sync.ALLOWLIST.read_text()
        code, _, err = self.run_allow("rekey")
        self.assertEqual((code, sync.ALLOWLIST.read_text()), (1, before))
        self.assertIn("a person re-keys the allow list", err)
        self.assertEqual(self.run_allow("rekey", "--copy", str(sync.ALLOWLIST))[0], 1)
        self.assertEqual(self.run_allow("rekey", "--dry-run")[0], 0)  # anyone may look
        self.assertEqual(sync.ALLOWLIST.read_text(), before)
        self.assertFalse((sync.STATE / "person-decisions.json").exists())

    def test_a_person_rekeys_the_list_and_only_decisions_that_were_in_order_are_recorded_as_theirs(self):
        good, patched = self.approved("public-ip", IP), self.approved("other-home-dir", HOME)
        self.write(good, patched)
        with mock.patch.object(sync, "person_at_terminal", return_value=True), mock.patch("builtins.input", return_value=sync.CONFIRMATION), \
                mock.patch.object(sync, "unrecorded_decisions", return_value={sync.ALLOWLIST.name: dict([patched])}):
            code, out, _ = self.run_allow("rekey", agent=False)
        self.assertEqual(code, 0)
        recorded = json.loads((sync.STATE / "person-decisions.json").read_text())[sync.ALLOWLIST.name]
        self.assertEqual(recorded, {sync.finding_id("public-ip", IP): sync._decision_digest(good[1])})
        self.assertEqual(set(json.loads(sync.ALLOWLIST.read_text())["entries"]),
                         {sync.finding_id("public-ip", IP), sync.finding_id("other-home-dir", HOME)})

    def test_the_reviewed_findings_are_named_under_the_key_and_every_decision_stays(self):
        mail = "someone" + "@" + "corp.test"
        fid, other = sync.finding_id("email", mail), sync.finding_id("email", "x" + mail)
        entry = {"kind": "email", "masked": "som…", "reason": "made up", "authorized_by": "A Person", "date": "2026-11-21"}
        self.write()
        sync.save_reviewed({fid: entry})
        before = sync.REVIEWED.read_text()
        self.assertIn(fid, before)  # the plain hash, which a list of addresses leads back from
        self.assertEqual(self.run_allow("rekey", "--dry-run")[0], 0)
        self.assertEqual((self.run_allow("rekey")[0], sync.REVIEWED.read_text()), (1, before))  # an agent
        with mock.patch.object(sync, "person_at_terminal", return_value=True), mock.patch("builtins.input", return_value=sync.CONFIRMATION):
            self.assertEqual(self.run_allow("rekey", agent=False)[0], 0)
            self.assertIn("already named under a key", self.run_allow("rekey", agent=False)[1])
        self.assertNotIn(fid, sync.REVIEWED.read_text())
        self.assertEqual((sync.load_reviewed(), sync.reviewed_problems()), ({fid: entry}, []))
        self.assertEqual(sync.decisions_at(None)[sync.REVIEWED.name], {fid: entry})  # so the published plain names still answer for it
        self.assertEqual(sync.Redactor().leaks(line(text=mail)), [])

        names = sync.save_reviewed({fid: entry, other: entry})  # a later acceptance
        self.assertEqual(sync.load_reviewed(), {fid: entry, other: entry})
        self.assertNotIn(other, sync.REVIEWED.read_text())
        self.assertEqual((sync.STATE / sync.REVIEWED_NAMES).stat().st_mode & 0o777, 0o600)
        (sync.STATE / sync.REVIEWED_NAMES).unlink()  # another machine: the names say nothing and waive nothing there
        self.assertEqual(set(sync.load_reviewed()), set(names.values()))
        self.assertEqual(sync.Redactor().leaks(line(text=mail)), ["email"])
        third = sync.finding_id("email", "y" + mail)
        sync.save_reviewed({**sync.load_reviewed(), third: entry})
        self.assertLess(set(names.values()), set(json.loads(sync.REVIEWED.read_text())["findings"]))  # they are kept as they are
        self.assertIn(third, sync.load_reviewed())

    def test_renaming_a_published_review_survives_a_stop_and_checks_the_local_correspondence(self):
        import delegation
        from types import SimpleNamespace

        fid = unkeyed_id("email", "fixture" + "@" + "example.invalid")
        entry = {"kind": "email", "masked": "f…", "reason": "fixture", "authorized_by": "Person", "date": "2026-12-24"}
        reviews = {fid: entry}
        ids = {"scheme": "hmac-sha256", "key": sync.finding_key_id()}
        sync.save_reviewed(reviews)
        before = sync.REVIEWED.read_text()
        with mock.patch.object(sync.decisions_store, "save_reviewed", side_effect=InterruptedError):
            with self.assertRaises(InterruptedError):
                sync.save_reviewed(reviews, ids)
        self.assertEqual(sync.REVIEWED.read_text(), before)
        self.assertEqual(sync.load_reviewed(), reviews)
        self.assertEqual(sync.reviewed_names()[sync.reviewed_name(fid)], fid)

        sync.save_reviewed(reviews, ids)
        # The published ancestor has only the old name. A warm check must agree with a fresh one.
        with (mock.patch.object(sync, "has_jj", return_value=True),
              mock.patch.object(sync, "jj_commits", return_value=[{"commit_id": "base"}]),
              mock.patch.object(sync, "jj", return_value=SimpleNamespace(returncode=0, stdout=before)),
              mock.patch.object(delegation, "recorded", return_value={}),
              mock.patch.object(delegation, "fingerprint", return_value=b"fixture")):
            self.assertEqual(sync.unrecorded_decisions(), {})
            with mock.patch.object(sync, "reviewed_names", return_value={}):
                self.assertIn(sync.reviewed_name(fid), sync.unrecorded_decisions()[sync.REVIEWED.name])
            sync.save_reviewed({fid: {**entry, "reason": "changed after publication"}})
            self.assertIn(fid, sync.unrecorded_decisions()[sync.REVIEWED.name])

    def test_a_failed_public_replace_preserves_the_previous_file_and_the_private_map(self):
        ids = {"scheme": "hmac-sha256", "key": sync.finding_key_id()}
        first, second = "1" * 32, "2" * 32
        sync.save_reviewed({first: {"kind": "email"}}, ids)
        before = sync.REVIEWED.read_bytes()
        replace = os.replace

        def interrupted(source, target):
            if Path(target) == sync.REVIEWED:
                raise InterruptedError
            return replace(source, target)

        with mock.patch.object(os, "replace", interrupted), self.assertRaises(InterruptedError):
            sync.save_reviewed({second: {"kind": "email"}})
        self.assertEqual(sync.REVIEWED.read_bytes(), before)
        self.assertEqual(set(sync.reviewed_names().values()), {first, second})

    def test_workspaces_keep_each_others_private_review_names(self):
        from concurrent.futures import ThreadPoolExecutor

        ids = {"scheme": "hmac-sha256", "key": sync.finding_key_id()}
        findings = [f"{i:032x}" for i in range(8)]

        def add(fid):
            return sync.save_reviewed({fid: {"kind": "email"}}, ids)[fid]

        # The workspaces have separate published files. Only their private record is shared.
        with mock.patch.object(sync.decisions_store, "save_reviewed"), ThreadPoolExecutor(max_workers=4) as pool:
            names = list(pool.map(add, findings))
        self.assertEqual(sync.reviewed_names(), dict(zip(names, findings)))

    def test_a_damaged_private_name_record_is_not_overwritten(self):
        ids = {"scheme": "hmac-sha256", "key": sync.finding_key_id()}
        sync.save_reviewed({"1" * 32: {"kind": "email"}}, ids)
        before = sync.REVIEWED.read_bytes()
        path = sync.STATE / sync.REVIEWED_NAMES
        for raw in ("{", "[]", json.dumps({"a" * 32: []})):
            path.write_text(raw)
            with self.assertRaises(sync.TraceInputError):
                sync.save_reviewed({"2" * 32: {"kind": "email"}})
            self.assertEqual((path.read_text(), sync.REVIEWED.read_bytes()), (raw, before))

    def test_two_approved_entries_of_one_value_are_not_folded_into_one(self):
        first = self.approved("public-ip", IP)
        second = self.approved("public-ip", IP, fid=sync.finding_id("public-ip", IP), reason="another reason")
        copy = Path(self.tmp.name) / "copy.json"
        self.write(first, second, path=copy)
        before = copy.read_text()
        code, _, err = self.run_allow("rekey", "--copy", str(copy))
        self.assertEqual((code, copy.read_text()), (1, before))
        self.assertIn("nothing was written", err)


class Values(unittest.TestCase):
    """The values a machine marked are kept on it, privately, and two commands keeping at once lose neither's."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patches = [mock.patch.object(sync, "STATE", Path(self.tmp.name)),
                        mock.patch.object(sync, "FINDINGS_CACHE", Path(self.tmp.name) / "finding-values.json")]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def test_a_marked_value_is_kept_once_with_every_session_it_was_marked_in(self):
        r = redactor.Redactor((PAIRS, USER), {}, (KEY.hex(), [], []))
        r.kept = set()
        r(line(text=IP))
        self.assertEqual((sync.remember_marked(r, "session-one"), sync.remember_marked(r, "session-one")), (1, 0))
        again = redactor.Redactor((PAIRS, USER), {}, (KEY.hex(), [], []))
        again.kept = set()
        again(line(text=f"{IP} {HOME}"))
        self.assertEqual(sync.remember_marked(again, "another-session"), 2)
        kept = sync.load_findings_cache()
        self.assertEqual(kept[finding_id("public-ip", IP, KEY)], {"level": "redacted", "kind": "public-ip", "value": IP, "count": 0,
                                                                   "where": ["another-", "session-"]})
        self.assertEqual(sync.FINDINGS_CACHE.stat().st_mode & 0o777, 0o600)

    def test_what_another_command_kept_meanwhile_is_not_lost(self):
        row = lambda value: {"level": "redacted", "kind": "public-ip", "value": value, "count": 0, "where": {"s"}}
        sync.remember_findings({"a" * 32: row(IP)})
        real = sync.load_findings_cache

        def loaded_late():
            """The other command's write lands just before this one reads under the lock: both rows are there after."""
            if not loaded_late.done:
                loaded_late.done = True
                sync.FINDINGS_CACHE.write_text(json.dumps({**real(), "b" * 32: {**row(IP2), "where": ["s"]}}))
            return real()

        loaded_late.done = False
        with mock.patch.object(sync, "load_findings_cache", loaded_late):
            sync.remember_findings({"c" * 32: row(HOME)})
        self.assertEqual(set(sync.load_findings_cache()), {"a" * 32, "b" * 32, "c" * 32})


if __name__ == "__main__":
    unittest.main()
