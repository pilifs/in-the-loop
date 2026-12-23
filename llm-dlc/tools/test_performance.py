#!/usr/bin/env python3
"""Tests for the speed-ups in sync.py and redaction_rules.py: each must give the results of the
code it replaced. Run: python3 llm-dlc/tools/test_performance.py
Every value here is made up, and those that look like secrets are assembled at run time, so that
this file's own transcript raises no finding."""
import ast
import base64
import builtins
import contextlib
import gzip
import hashlib
import io
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import uuid
from collections import Counter
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import detections
import measure
import promotion
import redaction_rules
import redactor
import verified_bytes
import sync
import trace_uploader
import transfers
from redaction_rules import EMAIL_RE, WIN_USER_RE, email_spans
sys.path.append(str(Path(__file__).resolve().parents[2] / "lib/tools"))
from cost_tier import cost  # noqa: E402

# No test reaches R2: the real token file, if this machine has one, is never read.
trace_uploader.R2_CREDENTIALS = Path(tempfile.gettempdir()) / "llm-traces-tests-no-r2-credentials"

USER = "qzuser"
SECRET = "made" + "up" + "-local-" + "value-0001"
PAIRS = [("/ho" + "me/" + USER, "~", 0, "home"), ("zorbhost", "host", re.I, "hostname"),
         (USER + "@corp" + ".test", "user@example.com", re.I, "email"), (SECRET, "[REDACTED:local-secret]", 0, "local-secret")]


def patch_both(name: str, new) -> contextlib.ExitStack:
    """Patch a helper redactor.py defines and sync.py imports, in both modules, with one object."""
    stack = contextlib.ExitStack()
    for module in (sync, redactor, verified_bytes):
        if not hasattr(module, name):
            continue
        stack.enter_context(mock.patch.object(module, name, new))
    return stack


STATE = tempfile.TemporaryDirectory()  # the caches and measurements of these tests, not this machine's


def setUpModule():
    state = Path(STATE.name)
    repo = state / "repo"
    repo.mkdir(exist_ok=True)
    mock.patch.object(sync, "REPO", repo).start()
    for name, path in (("STATE", state), ("TRANSCRIPT_CACHE", state / "transcript-cache.json"),
                       ("SCAN_CACHE", state / "scan-cache.json"), ("PERF_LOG", state / "perf.jsonl")):
        mock.patch.object(sync, name, path).start()
    mock.patch.object(sync, "CHECK_CACHE", state / "check-cache.json").start()
    mock.patch.object(sync, "SYNC_CACHE", state / "sync-cache.json").start()
    mock.patch.object(sync, "UPLOADS", state / "uploads.json").start()
    # The record of the values a redactor marked (sync.remember_marked) is bound to the state folder at import: with
    # the folder alone patched, a test that seals a log again wrote this machine's own record when the file was run
    # directly (an independent review, 2026-12-04).
    mock.patch.object(sync, "FINDINGS_CACHE", state / sync.FINDINGS_CACHE.name).start()
    sync._FINDING_KEYS.clear()
    # No slot of this host's budget, and nothing sealed into this machine's private archive, however the file is run
    # (the test runner sets both; `python3 test_performance.py` does not).
    mock.patch.dict(os.environ, {"ITL_TRANSFERS_HOME": str(state / "transfers"), "ITL_ORIGINALS_OFF": "1"}).start()
    # These tests name where the sessions are (sync.claude_project_dir): this machine's Codex sessions are not among them.
    mock.patch.object(sync.codex_rollout, "SESSIONS", state / "no-codex-sessions").start()


def tearDownModule():
    mock.patch.stopall()
    STATE.cleanup()


class Reference(redaction_rules.Rules):
    """The rules as they ran before the speed-ups: every pattern over every string, EMAIL_RE itself,
    no hints and no gates."""

    def __call__(self, jsonl):
        out = []
        for line in jsonl.splitlines():
            try:
                obj = json.loads(line)
            except ValueError:
                out.append(self.string(line))
                continue
            out.append(json.dumps(redaction_rules._walk(redaction_rules._scrub(obj), self.string),
                                  ensure_ascii=False, separators=(",", ":")))
        return ("\n".join(out) + "\n" if out else "").encode()

    def hits_of_line(self, line):
        leaks, reviewable = [], []
        try:
            obj = json.loads(line)
        except ValueError:
            self._leaks_in(line, leaks)
            self._reviewable_in(line, reviewable)
            return leaks, reviewable
        for s in redaction_rules._strings(obj):
            self._leaks_in(s, leaks)
            self._reviewable_in(s, reviewable)
        if redaction_rules._unscrubbed(obj):
            leaks.append(("account-id", redaction_rules.ACCOUNT_ID_HIT))
        return leaks, reviewable

    def _reviewable_in(self, s, out):
        s = redaction_rules.ANSI_RE.sub("", s)
        for kind, rx, keep in self.review_res:
            out += [(kind, m.group(0)) for m in rx.finditer(s)
                    if keep(m.group(0)) and not (kind == "public-ip" and redaction_rules._is_version(m))]

    def string(self, text):
        for _kind, rx, rep in self.literals:
            text = rx.sub(lambda _m, r=rep: r, text)
        for _kind, rx, rep in self.secret_res:
            text = rx.sub(rep, text)
        text = EMAIL_RE.sub(lambda m: m.group(0) if self._public_email(m.group(0)) else "[REDACTED:email]", text)
        text = WIN_USER_RE.sub(self._win_user, text)
        if self.user_re:
            text = self.user_re.sub("user", text)
        return text

    def _leaks_in(self, s, out):
        for kind, rx, _ in self.literals + [r for r in self.secret_res if r[0] not in redaction_rules.UNAUDITED_KINDS]:
            out += [(kind, m.group(0)) for m in rx.finditer(s)]
        out += [("email", m.group(0)) for m in EMAIL_RE.finditer(s) if not self._public_email(m.group(0))]
        out += [("windows-user", m.group(0)) for m in WIN_USER_RE.finditer(s) if self._win_user(m) != m.group(0)]
        if self.user_re:
            out += [("username", m.group(0)) for m in self.user_re.finditer(s)]


# Pieces that the rules care about, Unicode case variants among them (ſ folds to s, the Kelvin
# sign to k, İ to i under re.I), glued at random into strings.
PIECES = ["pass" + "word=", "PASS" + "WORD: ", "pa\u017f\u017fword=", "api_\u212aey=", "secret", "SECRET_KEY=",
          "TO" + "KEN=", "credentials:", "_AUTH=", "authorization: basic ", "Bearer ", "aut\u0130", "s" + "k-ant-",
          "gh" + "p_", "AK" + "IA", "x-api-key: ", "-u ", "--user=", "https://", "://", "@", "a@b.co", "x@y.example.com",
          "z@users.noreply.github.com", ".", "_", "-", "+", "%", ":", "=", "/", "\\", "\\n", "\\t", " ", "\"", "'", "\n",
          "[", "]", "{", "${", "<", USER, USER.upper(), "/mnt/c/Users/", "C:\\Users\\", "Public", "zorbhost", "ZORBHOST",
          SECRET, "/ho" + "me/zed", "/Us" + "ers/zed", "203.0." + "113.9", "fe80::1", "0a:1b:2c" + ":3d:4e:5f", "\x1b[31m",
          "accountUuid\": \"", "-----BEGIN RSA PRIVATE KEY-----", "-----END RSA PRIVATE KEY-----", "eyJ", "ya29.", "hf_"]


def random_text(rng: random.Random) -> str:
    parts = []
    for _ in range(rng.randint(1, 14)):
        if rng.random() < 0.6:
            parts.append(rng.choice(PIECES))
        else:
            alphabet = rng.choice(["abcxyz", "ABC" + "def0123456789", "abc.-_+%", "0123456789abcdef", "aZ09+/="])
            parts.append("".join(rng.choice(alphabet) for _ in range(rng.choice([1, 2, 5, 12, 25, 45]))))
    return "".join(parts)


class Emails(unittest.TestCase):
    def test_the_same_matches_as_the_pattern(self):
        rng = random.Random(7)
        alphabet = "ab1.-_+%@ :/x"
        for _ in range(30000):
            s = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 30)))
            if rng.random() < 0.3:
                s = s.replace("x", "co")
            self.assertEqual(list(email_spans(s)), [m.span() for m in EMAIL_RE.finditer(s)], s)

    def test_a_match_right_after_another_starts_where_it_ended(self):
        for s in ("a@b.cc.x@d.ee", "a@b.cc%x@d.ee", "a@b.cc@d.ee", "a@b.cc+@d.ee", ".a@b.cc", "@a@b.cc", "a@b.c-d.ee-"):
            self.assertEqual(list(email_spans(s)), [m.span() for m in EMAIL_RE.finditer(s)], s)

    def test_a_long_run_is_linear(self):
        rules = redaction_rules.Rules([], "nobody")
        for s in ("a" * 32000, "a" * 32000 + "@", "a" * 32000 + "@x", ("a" * 50 + "@") * 600):
            started = time.perf_counter()
            self.assertEqual(rules.string(s), s)
            rules.hits_of_line(s)
            self.assertLess(time.perf_counter() - started, 0.5, len(s))


class Rules(unittest.TestCase):
    """The rules with their hints and email_spans against the reference, on made-up text."""

    def setUp(self):
        self.new, self.old = redaction_rules.Rules(PAIRS, USER), Reference(PAIRS, USER)

    def test_redaction_is_unchanged(self):
        rng = random.Random(11)
        for _ in range(20000):
            s = random_text(rng)
            self.assertEqual(self.new.string(s), self.old.string(s), repr(s))

    def test_findings_are_unchanged(self):
        rng = random.Random(13)
        for _ in range(20000):
            s = random_text(rng)
            line = json.dumps({"text": s, s[:8]: [s[::-1]]}, ensure_ascii=False)
            self.assertEqual(self.new.hits_of_line(line), self.old.hits_of_line(line), repr(s))
            self.assertEqual(self.new.hits_of_line(s), self.old.hits_of_line(s), repr(s))

    def test_a_hint_never_hides_a_match(self):
        rng = random.Random(17)
        env = next(rx for kind, rx, _ in self.new.secret_res if kind == "env-secret")
        for _ in range(20000):
            s = random_text(rng)
            if env.search(s):
                self.assertTrue(self.new._may_match("env-secret", s), repr(s))

    def test_a_replaced_username_pattern_is_not_hinted(self):
        self.new.user_re = re.compile("other")
        self.assertIn(("username", "other"), self.new.hits_of_line("an other one")[0])


# What the gates name, in and out of case, glued into the random text of the gate tests.
GATE_PIECES = ["gAAA" + "AA" + "madeUpQUJD" * 7,  # the shape of encrypted reasoning, no real bytes
               "?X-Amz-" + "Signature=", "&X-Goog-" + "Credential=", "&sig=", "%26Policy%3D", "\\u0026Key-Pair-Id=", "&amp;Signature=",
               "gl" + "pat-", "xo" + "xb-", "np" + "m_", "k_" + "live_", "S" + "G.", "/api/" + "webhooks/", "cookie",
               "COOKIE", "Set-Cookie: ", "gh" + "s_", "github" + "_pat_", "AI" + "za", "https://hooks." + "slack.com/services/",
               "basic ", "BASIC ", "baſic ", "-----BEGIN ", "k-" + "lf-", "s" + "k-", "userID\": \"", "Users",
               "/home/", "x-api-key=", "Key=", "tokeɴ", "ya29.", "1.2.3", ".4", "ab:cd", ":ef:", "Zz09" * 11,
               # Whole matches of the rules no other piece completes, made up.
               "AK" + "IA" + "ZQZQ" * 4 + " ", "https://" + "disc" + "ord.com/api/" + "webhooks/1/ab", "ey" + "Jabcdefgh.ey"
               + "Jabcdefgh.abcdefgh", "np" + "m_" + "a1" * 18 + " ", "S" + "G." + "a" * 22 + "." + "b" * 43,
               "s" + "k_live_" + "a" * 20, "p" + "k-lf-" + "a1b2" * 4, "https://" + "bob:pw" + "x@h", USER + "@corp" + ".test"]


def gated_text(rng: random.Random) -> str:
    parts = []
    for _ in range(rng.randint(1, 10)):
        r = rng.random()
        if r < 0.35:
            parts.append(rng.choice(GATE_PIECES))
        elif r < 0.7:
            parts.append(rng.choice(PIECES))
        else:
            alphabet = rng.choice(["abcxyz", "ABC" + "def0123456789", "abc.-_+%", "0123456789abcdef:", "aZ09+/=-_"])
            parts.append("".join(rng.choice(alphabet) for _ in range(rng.choice([1, 2, 5, 12, 25, 45]))))
    return "".join(parts)


def gated_line(rng: random.Random) -> str:
    """A JSON line of several strings, so that a gate passes on one string for a rule that matches
    another, or on none."""
    texts = [gated_text(rng) for _ in range(rng.randint(1, 5))]
    obj = {"type": "user", "message": {"content": texts[:-1]}, texts[-1][:6]: texts[-1]}
    return json.dumps(obj, ensure_ascii=rng.random() < 0.2)


class Gates(unittest.TestCase):
    """The per-line gates of redaction_rules.GATES: never wrong about a line a rule matches."""

    def setUp(self):
        self.new, self.old = redaction_rules.Rules(PAIRS, USER), Reference(PAIRS, USER)

    def test_every_gate_holds_wherever_its_rule_matches(self):
        rng = random.Random(23)
        plan = self.new._plan()
        rules = ([(rx, g) for (_k, rx, _r), (g, _m, _f) in zip(self.new.literals + self.new.secret_res, plan.leaks)]
                 + [(rx, g) for (_k, rx, _keep), (g, _m, _f) in zip(self.new.review_res, plan.review)])
        self.assertTrue(all(g >= 0 for _rx, g in rules), "every rule here has a gate")
        tested = Counter()
        for _ in range(30000):
            s = gated_text(rng)
            lowered = s.lower() if s.isascii() else None
            for rx, g in rules:
                if rx.search(s):
                    tested[rx.pattern] += 1
                    self.assertTrue(plan.tests[g](s, lowered), (rx.pattern, s))
        self.assertEqual(len(tested), len(rules), "every rule matched at least once")

    def test_ignorecase_words_on_ascii_text_compare_as_re_I_does(self):
        rng = random.Random(29)
        test = redaction_rules._gate_test(redaction_rules.Gate(("basic", "key"), ignorecase=True))
        rx = re.compile("basic|key", re.I)
        for _ in range(20000):
            s = "".join(rng.choice("bBaAsSiIcCkKeEyY ſKİı") for _ in range(rng.randint(0, 9)))
            self.assertEqual(test(s, s.lower() if s.isascii() else None), rx.search(s) is not None, repr(s))

    def test_gate_patterns_hold_no_assertion(self):
        def opcodes(parsed):
            for op, av in parsed:
                yield op
                for x in (av if isinstance(av, (list, tuple)) else [av]):
                    if isinstance(x, re._parser.SubPattern):
                        yield from opcodes(x)
                    elif isinstance(x, (list, tuple)):
                        for y in x:
                            if isinstance(y, re._parser.SubPattern):
                                yield from opcodes(y)
        forbidden = {re._constants.AT, re._constants.ASSERT, re._constants.ASSERT_NOT, re._constants.GROUPREF}
        for kind, gate in redaction_rules.GATES.items():
            for word in gate.words:
                self.assertNotIn("\x00", word, kind)
            if gate.pattern:
                self.assertFalse(forbidden & set(opcodes(re._parser.parse(gate.pattern))), kind)
        self.assertTrue(forbidden & set(opcodes(re._parser.parse(r"a\bb"))), "the check sees an assertion")

    def test_no_match_is_shorter_than_its_minimum(self):
        rng = random.Random(31)
        plan = self.new._plan()
        patterns = ([(rx, m) for (_k, rx, _r), (_g, m, _f) in zip(self.new.literals + self.new.secret_res, plan.leaks)]
                    + [(rx, m) for (_k, rx, _keep), (_g, m, _f) in zip(self.new.review_res, plan.review)])
        self.assertTrue(any(m >= 20 for _rx, m in patterns))
        for _ in range(20000):
            s = gated_text(rng)
            for rx, minimum in patterns:
                for m in rx.finditer(s):
                    self.assertGreaterEqual(len(m.group(0)), minimum, rx.pattern)

    def test_redaction_and_findings_are_those_of_the_ungated_rules(self):
        rng = random.Random(37)
        for _ in range(8000):
            line = gated_line(rng)
            self.assertEqual(self.new(line), self.old(line), line)
            self.assertEqual(self.new.hits_of_line(line), self.old.hits_of_line(line), line)
            text = line[3:-2]  # not JSON: the line is one string
            self.assertEqual(self.new(text), self.old(text), text)
            self.assertEqual(self.new.hits_of_line(text), self.old.hits_of_line(text), text)

    def test_a_rule_runs_on_what_an_earlier_one_wrote(self):
        """A literal whose replacement is a bearer token: the line held no "bearer", but once the
        literal is replaced, the bearer rule runs on the string."""
        pairs = [("zzplace", "Bearer " + "Q" * 24, 0, "redact.txt literal")]
        new, old = redaction_rules.Rules(pairs, USER), Reference(pairs, USER)
        line = json.dumps({"a": "see zzplace here", "b": "nothing"})
        self.assertIn(b"[REDACTED:bearer]", old(line))
        self.assertEqual(new(line), old(line))

    def test_a_line_that_passes_no_gate_runs_only_ungated_rules(self):
        plan = self.new._plan()
        passed = self.new._passed(plan.tests, "\x00".join(["plain words", "and more"]))
        self.assertFalse(any(passed))
        self.assertEqual([g for g, _m, _f in plan.leaks + plan.review if g < 0], [])

    def test_colour_codes_are_removed_before_the_review_gates(self):
        line = json.dumps({"a": "203.0." + "\x1b[0m" + "113.9 x", "b": "y"})
        self.assertEqual(self.new.hits_of_line(line), self.old.hits_of_line(line))
        self.assertIn("public-ip", [k for k, _v in self.new.hits_of_line(line)[1]])

    def test_replaced_rules_run_ungated(self):
        r = redaction_rules.Rules(PAIRS, USER)
        r.literals = [("local-secret", re.compile("pl" + "ain"), "x")]
        self.assertIn(("local-secret", "plain"), r.hits_of_line(json.dumps({"a": "plain words"}))[0])
        self.assertEqual(r(json.dumps({"a": "plain words"})), b'{"a":"x words"}\n')


class Snapshots(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.patches = [mock.patch.object(sync, "REPO", root), mock.patch.object(sync, "TRACES", root / "traces")]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def test_sizes_come_from_the_bytes_in_hand(self):
        data = b'{"a":1}\n{"b":2}\n'
        with mock.patch.object(sync.gzip, "decompress", side_effect=AssertionError("read back")):
            first = sync.store_log("s1", data)
            again = sync.store_log("s1", data)
        self.assertEqual(first, again)
        self.assertEqual({k: first[k] for k in ("bytes", "lines", "gzip_bytes")}, sync.log_info("s1", first["sha256"]))
        self.assertEqual(gzip.decompress(sync.log_path("s1", first["sha256"]).read_bytes()), data)

    def test_an_unchanged_file_is_not_written(self):
        path = Path(self.tmp.name) / "f.txt"
        self.assertTrue(sync.write_if_changed(path, "x\n"))
        stamp = path.stat().st_mtime_ns
        time.sleep(0.01)
        self.assertFalse(sync.write_if_changed(path, "x\n"))
        self.assertEqual(path.stat().st_mtime_ns, stamp)
        self.assertTrue(sync.write_if_changed(path, "y\n"))
        self.assertEqual(path.read_text(), "y\n")

    def test_prefix_digests_agree_with_startswith(self):
        rng = random.Random(3)
        data = bytes(rng.randrange(256) for _ in range(500))
        lengths = {0, 1, 17, 250, 499, 500, 501, 900}
        digests = sync.prefix_digests(data, lengths)
        self.assertEqual(set(digests), {n for n in lengths if n <= len(data)})
        for n, digest in digests.items():
            self.assertEqual(digest, sync.hashlib.sha256(data[:n]).hexdigest())

    def test_check_reads_each_log_once_and_still_finds_a_rewritten_one(self):
        current, prefix, other = b'{"n":1}\n{"n":2}\n{"n":3}\n', b'{"n":1}\n', b'{"n":9}\n'
        shas = [sync.store_log("s1", d)["sha256"] for d in (current, prefix, other)]
        m = {"schema": sync.SCHEMA, "log": {"sha256": shas[0]}, "subagents": [], "stats": {"usage": {}},
             "commits": [{"change_id": "c1", "log_sha256": shas[1]}, {"change_id": "c2", "log_sha256": shas[2]},
                         {"change_id": "c3", "log_sha256": shas[0]}],
             "logs": {sha: {} for sha in shas}}
        loads = mock.Mock(wraps=sync.decompress)
        with patch_both("decompress", loads), mock.patch.object(sync, "load_log", side_effect=AssertionError), \
                mock.patch.object(sync, "metrics_problems", return_value=([], [])):
            errors, _, notes, _ = sync.check_sessions({"s1": m}, sync.Redactor(), remote=False)
        self.assertEqual(sorted(sync.sha256(c.args[0]) for c in loads.call_args_list),
                         sorted(sync.sha256(sync.log_path("s1", sha).read_bytes()) for sha in shas))
        self.assertIn("s1: 1 older log(s) are not a prefix of the current log, as after a redaction policy change", notes)
        self.assertEqual([e for e in errors if "log" in e and "summary" not in e], [])

    def test_a_log_not_matching_its_name_is_reported_and_compared_by_its_bytes(self):
        current, prefix = b'{"n":1}\n{"n":2}\n', b'{"n":1}\n'
        sha_current, sha_prefix = (sync.store_log("s1", d)["sha256"] for d in (current, prefix))
        sync.log_path("s1", sha_prefix).write_bytes(gzip.compress(b'{"n":7}\n'))
        m = {"schema": sync.SCHEMA, "log": {"sha256": sha_current}, "subagents": [], "stats": {"usage": {}},
             "commits": [{"change_id": "c1", "log_sha256": sha_prefix}], "logs": {sha_current: {}, sha_prefix: {}}}
        with mock.patch.object(sync, "metrics_problems", return_value=([], [])):
            errors, _, notes, _ = sync.check_sessions({"s1": m}, sync.Redactor(), remote=False)
        self.assertIn(f"s1: log {sha_prefix[:12]} content does not match its name", errors)
        self.assertTrue(any("not a prefix" in n for n in notes))


class Sync(unittest.TestCase):
    def test_global_files_are_rebuilt_once_and_langfuse_is_not_contacted(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ("a", "b", "c"):
                (Path(d) / f"{name}.jsonl").write_text("")
            (Path(d) / "repo" / "traces").mkdir(parents=True)
            fake = lambda p, *a, **k: {"session_id": p.stem, "stats": {"turns": 0, "tool_calls": 0},
                                       "log": {"sha256": "0" * 64, "bytes": 0}, "commits": []}
            # A repository and traces of the test's own: until 2026-12-04 it ran on this checkout's, and what cmd_sync
            # does to sessions that are not among its three (end_idle_elsewhere) it did to real ones' manifests.
            with mock.patch.object(sync, "claude_project_dir", return_value=Path(d)), \
                    mock.patch.object(sync, "REPO", Path(d) / "repo"), mock.patch.object(sync, "TRACES", Path(d) / "repo" / "traces"), \
                    mock.patch.object(sync, "running_session", return_value=None), \
                    mock.patch.object(sync, "LOOP_SUMMARIES", Path(d) / "loop-summaries"), \
                    mock.patch.object(sync, "process", side_effect=fake), \
                    mock.patch.object(sync, "write_index") as index, \
                    mock.patch.object(sync, "refresh_metrics", return_value=0) as elsewhere, \
                    mock.patch.object(sync, "render_elsewhere", return_value=0), \
                    mock.patch.object(sync, "bound_metrics", return_value=0) as bound, \
                    mock.patch.object(sync, "commit_index", return_value=None), \
                    mock.patch.object(sync, "repo_web_url", return_value=None), \
                    mock.patch.object(sync, "Redactor", return_value=mock.Mock(fingerprint=lambda: "f")), \
                    mock.patch.object(sync.subprocess, "Popen", side_effect=AssertionError("started a process")), \
                    mock.patch.object(sync.urllib.request, "urlopen", side_effect=AssertionError("network")), \
                    mock.patch.object(sync, "export_langfuse", side_effect=AssertionError("waited on Langfuse")), \
                    mock.patch("sys.stdout", io.StringIO()):
                sync.cmd_sync([])
        index.assert_called_once_with()
        self.assertEqual(elsewhere.call_args.args[0], {"a", "b", "c"})  # the transcripts here are processed instead
        bound.assert_called_once_with()  # and a file still holding its per-call tables is rewritten at this rendering

    def test_the_exporter_stops_at_the_first_failure(self):
        # Langfuse configured and no transcript on this machine, whatever this machine has: the stored log is sent.
        empty = Path(tempfile.mkdtemp(prefix="langfuse-test-"))
        self.addCleanup(shutil.rmtree, empty)
        with mock.patch.object(sync, "langfuse_config", return_value=("http://stub.invalid", "pk", "sk")), \
                mock.patch.object(sync, "claude_project_dir", return_value=empty), \
                mock.patch.object(sync, "load_manifest", return_value={"log": {"sha256": "0" * 64}}), \
                mock.patch.object(sync, "load_log", return_value=b'{"type":"user"}\n'), \
                mock.patch.object(sync, "export_langfuse", side_effect=OSError("down")) as export, \
                mock.patch.object(sync, "log"):
            self.assertEqual(sync.cmd_langfuse(["s1", "s2:live"]), 1)
        export.assert_called_once()

    def test_the_other_workspaces_folders_are_one_jj_call_whatever_their_number(self):
        """`workspace_roots` is asked once by every command that looks for a log in another workspace. A call for
        each workspace's folder was 37 processes and half a second here. A jj whose listing cannot name a folder
        is still asked for each, and gives the same list."""
        here, asked = Path("/made-up/checkout"), []
        folders = {"default": str(here), "side": "/made-up/checkout-side", "old": "", "more": "/made-up/checkout more"}

        def jj(*args):
            asked.append(args)
            if args[1:3] == ("workspace", "root"):
                return subprocess.CompletedProcess(args, 0 if folders[args[-1]] else 1, folders[args[-1]] + "\n", "")
            if "root" in args[-1]:
                listed = "".join(f"{name}\0{folder}\0" for name, folder in folders.items())
                return subprocess.CompletedProcess(args, 1 if refuses else 0, "" if refuses else listed, "")
            return subprocess.CompletedProcess(args, 0, "".join(f"{name}\n" for name in folders), "")

        want = [Path("/made-up/checkout-side"), Path("/made-up/checkout more")]
        with mock.patch.object(sync, "jj", jj), mock.patch.object(sync, "REPO", here):
            for refuses, calls in ((False, 1), (True, 2 + len(folders))):
                asked.clear()
                self.assertEqual(sync.workspace_roots(), want)
                self.assertEqual(len(asked), calls, asked)
                self.assertTrue(all(a[0] == "--ignore-working-copy" for a in asked), asked)   # no snapshot, as before

    def test_the_stop_hook_reads_nothing_without_langfuse(self):
        with mock.patch.object(sync, "langfuse_config", return_value=None), \
                mock.patch.object(sync, "Redactor", side_effect=AssertionError("redacted")), \
                mock.patch("sys.stdin", io.StringIO(json.dumps({"transcript_path": "/nonexistent.jsonl"}))), \
                mock.patch.object(sync, "log") as log:
            sync.cmd_hook()
        log.assert_not_called()


class Stamp(unittest.TestCase):
    """A stamp is refused by open errors only; open warnings become allow-list proposals."""
    IP = "203.0." + "113.8"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        tmp = Path(self.tmp.name)
        self.patches = [mock.patch.object(sync, "ALLOWLIST", tmp / "allowlist.json"),
                        mock.patch.object(sync, "REVIEWED", tmp / "reviewed.json"),
                        mock.patch.object(redaction_rules, "write_stamp"),
                        mock.patch("sys.stdout", io.StringIO()), mock.patch("sys.stderr", io.StringIO())]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def finding(self, level, kind, value):
        return {sync.finding_id(kind, value): {"level": level, "kind": kind, "masked": sync._mask(value), "value": value,
                                               "count": 1, "where": {"s"}}}

    def test_an_open_value_of_a_review_kind_holds_no_stamp_up_and_nothing_is_proposed_for_it(self):
        # Until policy 10 the stamp carried it onto the allow list as a proposal, which `check` then warned of until a
        # person decided. It is redacted now, or will be before an upload, and waits for no one.
        out = io.StringIO()
        with mock.patch.object(sync, "open_findings", return_value=self.finding("warn", "public-ip", self.IP)), mock.patch("sys.stdout", out):
            self.assertEqual(sync.cmd_stamp([]), 0)
        redaction_rules.write_stamp.assert_called_once_with()
        self.assertEqual(sync.load_allowlist(), {})
        self.assertIn("note  1 value(s) of review kinds are redacted, or will be before an upload", out.getvalue())
        self.assertFalse(any(row.startswith("warn") for row in out.getvalue().splitlines()), out.getvalue())

    def test_an_open_error_refuses_it(self):
        found = self.finding("ERROR", "email", "someone" + "@" + "corp.test")
        with mock.patch.object(sync, "open_findings", return_value=found):
            self.assertEqual(sync.cmd_stamp([]), 1)
        redaction_rules.write_stamp.assert_not_called()

    def test_rules_that_differ_are_counted(self):
        old = redaction_rules.Rules(PAIRS, USER)
        new = redaction_rules.Rules(PAIRS + [("plainword", "[REDACTED:x]", 0, "redact.txt literal")], USER)
        lines = [json.dumps({"a": "a plainword here"}), json.dumps({"a": "nothing"}), "plainword raw"]
        self.assertEqual(sync.rules_differences(old, redaction_rules.Rules(PAIRS, USER), lines), 0)
        self.assertEqual(sync.rules_differences(old, new, lines), 2)

    def test_rules_compared_in_a_pool_count_as_in_one_process(self):
        source = Path(redaction_rules.__file__).read_text()
        api_key = 'r"\\bsk-[A-Za-z0-9_\\-]{20,}"'
        self.assertIn(api_key, source)
        stricter = source.replace(api_key, api_key.replace("{20,}", "{30,}"))
        rng = random.Random(41)
        lines = [gated_line(rng) for _ in range(300)] + [json.dumps({"k": "s" + "k-" + "ab12" * 6})] * 3
        lines.append(json.dumps({"k": "s" + "k-" + "ab12" * 9}))
        for processes in (1, 2):
            self.assertEqual(sync.compare_rules(source, source, (PAIRS, USER), iter(lines), processes), 0)
        one = sync.compare_rules(source, stricter, (PAIRS, USER), iter(lines), 1)
        self.assertGreaterEqual(one, 3)
        self.assertEqual(sync.compare_rules(source, stricter, (PAIRS, USER), iter(lines), 2), one)
        self.assertEqual(sync._above_stamp(source), redaction_rules.source_hash())

    def test_a_kept_date_is_written_back(self):
        with tempfile.TemporaryDirectory() as d:
            copy = Path(d) / "rules.py"
            copy.write_text(Path(redaction_rules.__file__).read_text())
            with mock.patch.object(redaction_rules, "__file__", str(copy)):
                self.patches[2].stop()
                try:
                    redaction_rules.write_stamp("2026-01-02T03:04:05+00:00")
                finally:
                    self.patches[2].start()
            self.assertIn('RULES_GENERATED = "2026-01-02T03:04:05+00:00"', copy.read_text())


class MadeUpRedactor(sync.Redactor):
    """sync's Redactor with the made-up literals of these tests instead of this machine's."""

    def __init__(self, reviewed=None):
        redactor.Redactor.__init__(self, (PAIRS, USER), reviewed or {})


class KeyedRedactor(MadeUpRedactor):
    """MadeUpRedactor as sync's Redactor is on a machine since policy 10: with a key for the ids of the review kinds
    (a made-up one), under which a value of such a kind is marked where a log is made, and the values a person
    approved (`approved`, which a test sets), which stay as found."""
    approved: list = []

    def __init__(self, reviewed=None):
        key = hashlib.sha256(b"a made-up key for these tests").digest()
        redactor.Redactor.__init__(self, (PAIRS, USER), reviewed or {}, (key.hex(), [list(pair) for pair in type(self).approved], []))
        self.reviewed = {**self.reviewed, **{self.id_of(kind, value): {} for kind, value in type(self).approved}}
        self.kept = set()


def made_up_transcript(rng: random.Random, lines: int) -> bytes:
    """JSON lines and broken ones, with every line break the decoder or splitlines knows, invalid
    UTF-8, and line separators both raw and escaped."""
    out = []
    for _ in range(lines):
        text = random_text(rng) + rng.choice(["", " x", "\\u2028", "é", "\x85", "\x0b"])
        line = (json.dumps({"type": "user", "text": text}, ensure_ascii=rng.random() < 0.5) if rng.random() < 0.7
                else text).encode()
        out.append(line + rng.choice([b"\n", b"\n", b"\r\n", b"\r", b"\xe2\x80\xa8", b"\xff\n", b"\xe2\x82\n"]))
    return b"".join(out)


class Caches(unittest.TestCase):
    """The transcript and scan caches give what redacting and scanning everything gives."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.patches = [mock.patch.object(sync, "REPO", root), mock.patch.object(sync, "TRACES", root / "traces")]
        for p in self.patches:
            p.start()
        self.r = MadeUpRedactor()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def test_decoding_is_that_of_read_text(self):
        rng = random.Random(5)
        path = Path(self.tmp.name) / "t.jsonl"
        for _ in range(300):
            raw = bytes(rng.choice(b"ab\n\r\xe2\x82\xac\xff\xc3\xa9 ") for _ in range(rng.randint(0, 40)))
            path.write_bytes(raw)
            self.assertEqual(sync.decoded(raw), path.read_text(errors="replace"), raw)

    def grow(self, full: bytes, rng: random.Random, cache: sync.LocalCache, steps: int = 25) -> int:
        """Sync ever longer prefixes of full, cut anywhere; each log must be the full redaction."""
        reused = 0
        for cut in sorted(rng.sample(range(1, len(full) + 1), steps)) + [len(full)]:
            raw = full[:cut]
            before = cache.entries.get("s1", {}).get("source_bytes", 0)
            data = sync.redacted_incrementally(raw, "s1", "s1", self.r, cache)
            self.assertEqual(data, self.r(sync.decoded(raw)), cut)
            reused += before > 0 and len(raw) >= before
            sync.store_log("s1", data)
        return reused

    def test_a_growing_transcript_is_redacted_as_a_whole(self):
        for seed in range(12):
            rng = random.Random(seed)
            cache = sync.LocalCache(None, "f")
            self.assertGreater(self.grow(made_up_transcript(rng, 60), rng, cache), 0)

    def test_nothing_is_reused_from_a_rewritten_transcript_or_a_damaged_log(self):
        rng = random.Random(21)
        cache = sync.LocalCache(None, "f")
        full = made_up_transcript(rng, 40)
        first = sync.redacted_incrementally(full, "s1", "s1", self.r, cache)
        sync.store_log("s1", first)
        rewritten = (USER + "@corp" + ".test").encode() + full[len(USER) + 10:] + made_up_transcript(rng, 3)
        self.assertEqual(sync.redacted_incrementally(rewritten, "s1", "s1", self.r, cache), self.r(sync.decoded(rewritten)))
        sync.store_log("s1", self.r(sync.decoded(rewritten)))
        entry = cache.entries["s1"]
        sync.log_path("s1", entry["log_sha256"]).write_bytes(gzip.compress(b'{"other":1}\n' * 9999))
        longer = rewritten + made_up_transcript(rng, 3)
        loads = mock.Mock(wraps=sync.load_log)
        with mock.patch.object(sync, "load_log", loads):
            self.assertEqual(sync.redacted_incrementally(longer, "s1", "s1", self.r, cache), self.r(sync.decoded(longer)))
        loads.assert_called_once()

    def test_entries_under_another_fingerprint_or_a_full_audit_are_not_used(self):
        path = Path(self.tmp.name) / "cache.json"
        cache = sync.LocalCache(path, "f1")
        cache.entries["k"] = {"x": 1}
        cache.save()
        self.assertEqual(sync.LocalCache(path, "f1").entries, {"k": {"x": 1}})
        self.assertEqual(sync.LocalCache(path, "f2").entries, {})
        self.assertEqual(sync.LocalCache(path, "f1", trusted=False).entries, {})
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        other = MadeUpRedactor()
        other.inputs = (PAIRS[:-1], USER)
        self.assertNotEqual(self.r.fingerprint(), other.fingerprint())

    def test_a_growing_log_is_scanned_as_a_whole(self):
        listed = {}
        reviewed = MadeUpRedactor()
        for seed in range(8):
            rng = random.Random(100 + seed)
            full = self.r(sync.decoded(made_up_transcript(rng, 80)))
            scans = sync.ScanCache(self.r, path=None)
            for cut in sorted({full.rfind(b"\n", 0, rng.randrange(len(full))) + 1 for _ in range(10)} | {len(full)}):
                data = full[:cut]
                found = scans.hits("s1", sync.sha256(data), data)
                text = data.decode(errors="replace")
                self.assertEqual(found["leaks"], redactor._counted(self.r.hits_of_text(text)[0]))
                self.assertEqual(found["review"], redactor._counted(self.r.hits_of_text(text)[1]))
                # judged the same way as the text: a reviewed false positive is left out and counted
                for kind, rows in found["review"].items():
                    listed.setdefault(next(iter(rows)), {})
                reviewed.reviewed = listed
                reviewed.skipped = sync.Counter()
                expected = reviewed.leaks(text), reviewed.review(text)
                skipped, reviewed.skipped = reviewed.skipped, sync.Counter()
                self.assertEqual((reviewed.cached_leaks(found), reviewed.cached_review(found)), expected)
                self.assertEqual(reviewed.skipped, skipped)
            self.assertTrue(scans.entries)

    def check(self, m, scans):
        with mock.patch.object(sync, "metrics_problems", return_value=([], [])):
            return sync.check_sessions({"s1": m}, self.r, remote=False, scans=scans)

    def test_check_says_a_redaction_nobody_reviewed_in_a_note_and_an_approval_since_in_another(self):
        ip, home = "203.0." + "113.5", "/ho" + "me/" + "bravo"
        text = "".join(json.dumps({"n": n, "text": t}) + "\n" for n, t in enumerate((f"section {ip}", f"under {home} and {ip}")))
        full = KeyedRedactor()(text)
        shas = [sync.store_log("s1", data)["sha256"] for data in (full, full[:full.index(b"\n") + 1])]
        m = {"schema": sync.SCHEMA, "log": {"sha256": shas[0]}, "subagents": [], "stats": {"usage": {}},
             "commits": [{"change_id": "c1", "log_sha256": shas[1]}], "logs": {sha: {} for sha in shas}}
        self.r = KeyedRedactor()
        scans = sync.ScanCache(self.r, path=None)
        errors, warnings, notes, _ = self.check(m, scans)
        self.assertEqual(warnings, [])  # until policy 10: a warning for each log, for a person to judge before a push
        self.assertEqual([e for e in errors if "summary.md" not in e], [])
        self.assertEqual([n for n in notes if "review kinds" in n],
                         ["s1: 2 value(s) of review kinds (other-home-dir ×1, public-ip ×1) are redacted in 2 log(s) not uploaded yet, "
                          "and nobody has reviewed them: `sync.py review` lists them, and an approval puts a value back"])
        self.assertEqual(scans.decided, {("s1", sha): "eligible" for sha in shas})  # nothing waits for a person
        with mock.patch.object(KeyedRedactor, "approved", [("public-ip", ip)]):
            self.r = KeyedRedactor()
            notes = self.check(m, sync.ScanCache(self.r, path=None))[2]
        self.assertIn("s1: 1 value(s) a person approved since stand redacted in 2 log(s) not uploaded yet: each log is sealed again "
                      "with them before its upload", notes)
        self.assertEqual(len([n for n in notes if "nobody has reviewed them" in n and "other-home-dir ×1)" in n]), 1)

    def test_check_scans_a_log_once_by_its_content(self):
        texts = ['{"ip":"203.0.' + '113.%d"}\n' % n for n in range(1, 4)]
        current = "".join(texts).encode()
        prefix, other = current[:len(texts[0])], texts[2].encode()
        shas = [sync.store_log("s1", d)["sha256"] for d in (current, prefix, other)]
        m = {"schema": sync.SCHEMA, "log": {"sha256": shas[0]}, "subagents": [], "stats": {"usage": {}},
             "commits": [{"change_id": "c1", "log_sha256": shas[1]}], "logs": {sha: {} for sha in shas}}
        path = Path(self.tmp.name) / "scan.json"
        scans = sync.ScanCache(self.r, path)
        first = self.check(m, scans)
        scans.save()
        # Three values of a review kind stand as found in logs not public yet. Until policy 10 that was a warning a log
        # and a state of its own; it is one note for the session now, and nothing waits for a person.
        self.assertEqual([w for w in first[1] if "public-ip" in w], [])
        (note,) = [n for n in first[2] if "public-ip" in n]
        self.assertIn("s1: 3 value(s) of review kinds (public-ip ×3) stand as found in 3 log(s) made before redaction policy 10", note)
        self.assertEqual(scans.decided, {("s1", sha): "eligible" for sha in shas})
        self.assertEqual(first, self.check(m, None))  # what scanning everything says
        scans = sync.ScanCache(self.r, path)
        self.assertEqual(set(scans.entries), set(shas))
        with mock.patch.object(self.r, "raw_hits", side_effect=AssertionError("scanned again")):
            self.assertEqual(self.check(m, scans), first)
        # the session's published files go through the cache too, by their content
        sync.summary_path("s1").write_text("written by zed" + "@corp" + ".test\n")
        found = self.check(m, scans)
        self.assertIn("s1: unredacted ['email'] in traces/s1/summary.md", found[0])
        self.assertEqual(found, self.check(m, None))
        with mock.patch.object(self.r, "raw_hits", side_effect=AssertionError("scanned again")):
            self.assertEqual(self.check(m, scans), found)
        sync.summary_path("s1").unlink()
        # a stored file that no longer holds its name's content is scanned for what it holds
        sync.log_path("s1", shas[2]).write_bytes(gzip.compress(b'{"ip":"198.51.' + b'100.4"}\n'))
        third = self.check(m, sync.ScanCache(self.r, path))
        self.assertIn(f"s1: log {shas[2][:12]} content does not match its name", third[0])
        # (what it holds: a fourth value of a review kind, said in the session's one note, as the others are)
        self.assertEqual(third[1], [])
        self.assertTrue(any("s1: 4 value(s) of review kinds (public-ip ×4) stand as found in 3 log(s)" in n for n in third[2]), third[2])


class Previews(unittest.TestCase):
    """scan, review and stamp read the caches sync and check fill, and say what reading nothing says."""
    IPS = ["203.0." + "113.%d" % n for n in range(1, 6)]

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.src = root / "project"
        (self.src / "s1" / "subagents").mkdir(parents=True)
        self.patches = [mock.patch.object(sync, "REPO", root), mock.patch.object(sync, "TRACES", root / "traces"),
                        mock.patch.object(sync, "claude_project_dir", return_value=self.src),
                        mock.patch.object(sync, "FINDINGS_CACHE", root / "values.json"),
                        mock.patch.object(sync, "older_than_stamp", return_value=False)]
        for p in self.patches:
            p.start()
        for f in (sync.TRANSCRIPT_CACHE, sync.SCAN_CACHE, sync.CHECK_CACHE, redactor.CheckCache.verified_store(sync.CHECK_CACHE)):
            f.unlink(missing_ok=True)
        self.r = MadeUpRedactor()
        # a session synced once, then grown; a subagent; a log not uploaded; one that is; a summary
        line = lambda n, text: json.dumps({"type": "user", "n": n, "text": text}) + "\n"
        self.transcript = self.src / "s1.jsonl"
        self.transcript.write_text(line(1, "at " + self.IPS[0]) + line(2, "mail " + USER + "@corp" + ".test"))
        cache = sync.transcript_cache(self.r)
        stored = sync.redacted_now(self.transcript, "s1", "s1", self.r, cache)[1]
        cache.save()
        with self.transcript.open("a") as f:
            f.write(line(3, "then " + self.IPS[1]) + line(4, "and " + self.IPS[0]))
        (self.src / "s1" / "subagents" / "agent-a.jsonl").write_text(line(1, "sub " + self.IPS[2]))
        pending = sync.store_log("s1", line(1, "pending " + self.IPS[3]).encode())["sha256"]
        public = sync.store_log("s1", line(1, "public " + self.IPS[4]).encode())["sha256"]
        sync.save_manifest("s1", {"logs": {sync.sha256(stored): {}, pending: {}, public: {"url": "u"}}})
        sync.summary_path("s1").write_text("written by zed" + "@corp" + ".test\n")

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    @staticmethod
    def rows(found):
        return {fid: (f["level"], f["kind"], f["masked"], f["count"], sorted(f["where"])) for fid, f in found.items()}

    def test_findings_from_the_caches_are_those_of_reading_everything(self):
        expected = sync.scanned_findings(MadeUpRedactor())
        self.assertEqual({f["kind"] for f in expected.values()}, {"public-ip", "email"})
        self.assertNotIn(sync.finding_id("public-ip", self.IPS[4]), expected)  # published: check's business
        self.assertEqual(self.rows(sync.open_findings(self.r, full=True)), self.rows(expected))
        transcripts = sync.TRANSCRIPT_CACHE.read_bytes()
        first = sync.open_findings(self.r)
        self.assertEqual(self.rows(first), self.rows(expected))
        self.assertEqual(sync.TRANSCRIPT_CACHE.read_bytes(), transcripts)  # names no stored log: not saved
        r = MadeUpRedactor()
        with mock.patch.object(r, "raw_hits", side_effect=AssertionError("scanned again")):
            self.assertEqual(self.rows(sync.open_findings(r)), self.rows(expected))
        # a finding a person reviewed is left out and counted, as reading everything does
        fid = sync.finding_id("public-ip", self.IPS[0])
        reviewed, plain = MadeUpRedactor({fid: {}}), MadeUpRedactor({fid: {}})
        self.assertEqual(self.rows(sync.open_findings(reviewed)), self.rows(sync.scanned_findings(plain)))
        self.assertNotIn(fid, sync.open_findings(MadeUpRedactor({fid: {}})))
        self.assertEqual(reviewed.skipped, plain.skipped)

    def test_a_full_preview_adds_to_the_caches_and_drops_nothing(self):
        other = MadeUpRedactor()
        stored = sync.ScanCache(other)
        stored.hits("s9", sync.sha256(b"x\n"), b"x\n")  # an entry of check's that no preview reads
        stored.save()
        sync.open_findings(self.r, full=True)
        kept = sync.ScanCache(MadeUpRedactor()).entries
        self.assertIn(sync.sha256(b"x\n"), kept)
        r = MadeUpRedactor()
        with mock.patch.object(r, "raw_hits", side_effect=AssertionError("scanned again")):
            sync.open_findings(r)

    def test_values_come_from_a_scan_or_reading_everything_again(self):
        found = sync.open_findings(self.r, values=True)  # scanned now: every value known
        self.assertTrue(all(f["value"] for f in found.values()))
        sync.FINDINGS_CACHE.unlink()
        rescan = mock.Mock(wraps=sync.scanned_findings)
        with mock.patch.object(sync, "scanned_findings", rescan):
            listed = sync.open_findings(MadeUpRedactor())  # listing needs no value
            rescan.assert_not_called()
            self.assertTrue(all("value" not in f for f in listed.values()))
            again = sync.open_findings(MadeUpRedactor(), values=True)
            rescan.assert_called_once()
        self.assertEqual({fid: f["value"] for fid, f in again.items()}, {fid: f["value"] for fid, f in found.items()})
        r = MadeUpRedactor()
        with mock.patch.object(r, "raw_hits", side_effect=AssertionError("scanned again")):
            self.assertEqual(sync.open_findings(r, values=True).keys(), found.keys())
        # a remembered value is used only when the id names it
        values = json.loads(sync.FINDINGS_CACHE.read_text())
        fid = next(iter(values))
        values[fid]["value"] += "x"
        sync.FINDINGS_CACHE.write_text(json.dumps(values))
        self.assertNotIn("value", sync.open_findings(MadeUpRedactor())[fid])

    def test_scan_prints_what_reading_everything_prints(self):
        def scan(*args):
            with mock.patch.object(sync, "Redactor", MadeUpRedactor), mock.patch("sys.stdout", io.StringIO()) as out:
                code = sync.cmd_scan(list(args))
            return code, out.getvalue()

        full = scan("--full")
        self.assertIn("public-ip ×3: " + sync._mask(self.IPS[0]) + ", " + sync._mask(self.IPS[1]), full[1])
        self.assertIn("s1 agent agent-a: ", full[1])
        self.assertEqual(scan(), full)
        with mock.patch.object(MadeUpRedactor, "raw_hits", side_effect=AssertionError("scanned again")):
            self.assertEqual(scan(), full)
        self.assertEqual(scan("s1"), full)

    def test_stamp_reads_from_the_caches_and_proposes_nothing(self):
        out = io.StringIO()
        with mock.patch.object(sync, "Redactor", MadeUpRedactor), mock.patch.object(sync, "ALLOWLIST", Path(self.tmp.name) / "a.json"), \
                mock.patch.object(redaction_rules, "write_stamp") as write, mock.patch("sys.stdout", out), \
                mock.patch("sys.stderr", io.StringIO()):
            sync.summary_path("s1").unlink()  # its email is an error, which refuses a stamp
            self.assertEqual(sync.cmd_stamp([]), 0)
            write.assert_called_once_with()
            self.assertEqual(sync.load_allowlist(), {})  # until policy 10: one proposal for each open warning
        self.assertEqual({row.split()[4] for row in out.getvalue().splitlines() if " warn " in row}, {sync._mask(ip).split()[0] for ip in self.IPS[:4]})
        self.assertIn("note  4 value(s) of review kinds", out.getvalue())
        self.assertFalse(any(ip in out.getvalue() for ip in self.IPS))


class WorkspaceBytes(unittest.TestCase):
    """One unpublished log in a checkout and an independent, verified ordinary archive copy."""

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        repo = self.root / "checkout"
        for name, path in (("REPO", repo), ("TRACES", repo / "traces"), ("SESSION_NOTES", repo / "notes"),
                           ("STATE", self.root / "state"), ("PRICING", repo / "pricing.json")):
            self.enterContext(mock.patch.object(sync, name, path))
        self.enterContext(mock.patch.dict(os.environ, {"ITL_ORIGINALS_OFF": "", "ITL_ORIGINALS_HOME": str(self.root / "archive"),
                                                      "ITL_ORIGINALS_CACHE": str(self.root / "catalog")}))
        self.enterContext(mock.patch.object(sync.artifacts, "log_from_archive", return_value=None))
        self.enterContext(mock.patch.object(sync, "older_than_stamp", return_value=False))
        self.data = b'{"text":"orchard sample"}\n'
        info = sync.store_log("s1", self.data)
        self.sha = info["sha256"]
        self.manifest = {"schema": sync.SCHEMA, "session_id": "s1", "log": info, "logs": {self.sha: {}},
                         "stats": {"usage": {}}}
        sync.save_manifest("s1", self.manifest)
        sync.summary_path("s1").write_text("Fixture session\n")
        sync.metrics_path("s1").write_text(json.dumps({"schema": sync.metrics.SCHEMA}))
        sync.PRICING.write_text("{}")
        bound = sync.services()
        self.bound = replace(bound, repo=replace(bound.repo, workspace_roots=lambda: []),
                             traces=replace(bound.traces, withdrawn_logs=set, verification_jobs=lambda: []))
        self.local = self.bound.traces.log_path("s1", self.sha)
        _, self.held = sync.artifacts.ordinary_log_paths(self.sha)
        sync.artifacts.retain_log(self.local, self.held, self.sha)
        self.assertFalse(self.local.samefile(self.held))

    def check(self, policy="A", state="ordinary", full=False):
        pairs = [] if policy == "A" else [("orchard sample", "[removed]", 0, "fixture-literal")]
        redact = redactor.Redactor((pairs, USER), {})
        folder = self.root / state
        checks = self.bound.state.CheckCache(redact, folder / "check-cache.json", trusted=not full)
        scans = self.bound.state.ScanCache(redact, folder / "scan-cache.json", trusted=not full)
        observed = Counter()
        file_digest, gz_read, read_bytes, open_file = hashlib.file_digest, gzip.GzipFile.read, Path.read_bytes, io.open

        def opened(path, *args, **kwargs):
            if path == self.local or path == str(self.local):
                observed["workspace opens"] += 1
            return open_file(path, *args, **kwargs)

        def digest(stream, *args):
            if Path(stream.name) == self.local:
                observed["compressed hashes"] += 1
            return file_digest(stream, *args)

        def inflate(stream, *args):
            data = gz_read(stream, *args)
            if stream.name == str(self.local):
                observed["workspace bytes inflated"] += len(data)
            if stream.name == str(self.held):
                observed["archive bytes inflated for verification"] += len(data)
            return data

        def payload(path):
            if path == self.held:
                observed["archive payload reads"] += 1
            return read_bytes(path)

        with (mock.patch.object(io, "open", opened), mock.patch.object(builtins, "open", opened),
              mock.patch.object(hashlib, "file_digest", digest), mock.patch.object(gzip.GzipFile, "read", inflate),
              mock.patch.object(Path, "read_bytes", payload), mock.patch.object(sync, "_check_session", wraps=sync._check_session) as checked,
              mock.patch.dict(sync.perf.counters, clear=True)):
            found = sync.check_sessions({"s1": self.manifest}, redact, False, scans, checks, rendered=False, bound=self.bound)
            observed["reported verifications"] = sync.perf.counters["workspace snapshot byte verifications"]
            observed["reported inflation"] = sync.perf.counters["workspace bytes inflated for identification"]
            observed["scan lines"] = sync.perf.counters["scan lines scanned (not cached)"]
        observed["sessions examined"] = checked.call_count
        scans.save()
        checks.save()
        return (found, scans.decided), observed

    def test_a_policy_change_reuses_verified_workspace_bytes_and_checks_its_own_literal(self):
        passes = [self.check(policy) for policy in ("A", "B", "A")]
        logs = {}
        retained = mock.Mock(wraps=logs.get)
        def emitted(policy):
            pairs = [] if policy == "A" else [("orchard sample", "[removed]", 0, "fixture-literal")]
            engine = redactor.Redactor((pairs, USER), {})
            for _ in range(2):
                cache = redactor.LocalCache(self.root / "transcript.json", engine.fingerprint())
                data = redactor.redacted_incrementally(self.data, "s1", engine, cache, retained)
                logs[sync.sha256(data)] = data
                cache.save()
            audit = redactor.redacted_incrementally(self.data, "s1", engine, None, retained)
            self.assertEqual(data, audit)
            return data, bool(sync.decision_file_leaks(self.data.decode(), engine))
        warm = [emitted(policy) for policy in ("A", "B", "A")]
        self.assertEqual(retained.call_count, 3)
        self.assertEqual([v[1] for v in warm], [False, True, False])
        self.assertEqual(warm[0], warm[2])
        self.assertNotEqual(warm[0][0], warm[1][0])
        full_a, full_b = [self.check(p, state="audit-" + p, full=True)[0] for p in ("A", "B")]
        key = "s1", self.sha
        self.assertEqual(full_a, (([], [], [], 0), {key: "eligible"}))
        error = f"s1: unredacted ['fixture-literal'] in log {self.sha[:12]}"
        self.assertEqual(full_b, (([error], [], [], 0), {key: "refused"}))
        self.assertEqual([outcome for outcome, _ in passes], [full_a, full_b, full_a])
        fields = ("compressed hashes", "workspace bytes inflated", "workspace opens", "archive payload reads", "sessions examined")
        counts = [tuple(reads[field] for field in fields) for _, reads in passes]
        self.assertEqual(counts[1:], [(0, 0, 0, 1, 1), (0, 0, 0, 0, 0)])
        self.assertEqual(counts[0], (1, len(self.data), 1, 1, 1))
        for _, reads in passes:
            self.assertEqual((reads["reported verifications"], reads["reported inflation"]),
                             (reads["compressed hashes"], reads["workspace bytes inflated"]))
            self.assertEqual(reads["archive bytes inflated for verification"], 0)
        outcome, reads = self.check(full=True)  # an audit in the warmed ordinary state reads the file again
        self.assertEqual(outcome, full_a)
        self.assertEqual(tuple(reads[field] for field in fields), counts[0])
        self.assertGreaterEqual(reads["archive bytes inflated for verification"], len(self.data))

    def test_new_byte_verifier_reidentifies_object_and_reuses_scanner_results(self):
        original, cold = self.check("B")
        first, warm = self.check("B")
        self.assertEqual(original, first)
        self.assertEqual(warm["compressed hashes"], 0)
        with mock.patch.object(verified_bytes, "BYTE_FORMAT", "second-verifier"):
            newer, migration = self.check("B")
            again, repeat = self.check("B")
            audited, full = self.check("B", full=True)
        self.assertEqual((newer, again, audited), (original,) * 3)
        self.assertEqual((cold["compressed hashes"], migration["compressed hashes"],
                          repeat["compressed hashes"], full["compressed hashes"]), (1, 1, 0, 1))
        self.assertEqual(migration["scan lines"], 0)
        self.assertGreater(full["scan lines"], 0)

    def test_same_size_corruption_is_reported_beside_a_good_archive_and_missing_bytes_invalidate_the_verdict(self):
        passing, _ = self.check()
        before = self.local.stat()
        replacement = self.local.with_suffix(".new")
        replacement.write_bytes(gzip.compress(self.data.replace(b"sample", b"simple"), compresslevel=sync.GZIP_LEVEL, mtime=0))
        os.utime(replacement, ns=(before.st_atime_ns, before.st_mtime_ns))
        replacement.replace(self.local)
        self.assertEqual((self.local.stat().st_size, self.local.stat().st_mtime_ns), (before.st_size, before.st_mtime_ns))
        (found, _), _ = self.check()
        self.assertIn(f"s1: log {self.sha[:12]} content does not match its name", found[0])
        self.local.unlink()
        self.assertEqual(self.check()[0], passing)
        self.held.unlink()
        (found, _), _ = self.check()
        self.assertIn(f"s1: trace check requires log {self.sha}, which has no verified copy", found[0])


class Checks(unittest.TestCase):
    """CheckCache: what check works out from content is looked up by that content, and gives what
    working it out again gives."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.patches = [mock.patch.object(sync, "REPO", root), mock.patch.object(sync, "TRACES", root / "traces"),
                        mock.patch.object(sync, "PRICING", root / "pricing.json")]
        for p in self.patches:
            p.start()
        (root / "pricing.json").write_text(json.dumps({"models": {}}))
        self.r = MadeUpRedactor()
        self.path = root / "check.json"
        self.scans = sync.ScanCache(self.r, path=None)

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def session(self):
        """A session of three logs, each a prefix of the next, and one that is not."""
        lines = [json.dumps({"type": "user", "n": n, "text": "made-up line %d" % n}) + "\n" for n in range(6)]
        logs = ["".join(lines[:2]).encode(), "".join(lines[:4]).encode(), "".join(lines).encode(), lines[5].encode()]
        shas = [sync.store_log("s1", d)["sha256"] for d in logs]
        m = {"schema": sync.SCHEMA, "log": {"sha256": shas[2]}, "subagents": [], "stats": {"usage": {}},
             "commits": [{"change_id": f"c{i}", "log_sha256": sha} for i, sha in enumerate(shas)],
             "logs": {sha: {} for sha in shas}}
        return m, shas

    def check(self, m, checks):
        problems = mock.Mock(return_value=([], []))
        with mock.patch.object(sync, "metrics_problems", problems):
            found = sync.check_sessions({"s1": m}, self.r, remote=False,
                                        scans=self.scans if checks else sync.ScanCache(self.r, path=None), checks=checks)
        return found

    def test_verified_snapshots_are_not_decompressed_again(self):
        m, shas = self.session()
        checks = sync.CheckCache(self.r, self.path)
        first = self.check(m, checks)
        checks.save()
        self.assertEqual(first, self.check(m, None))
        self.assertIn("s1: 1 older log(s) are not a prefix of the current log, as after a redaction policy change", first[2])
        checks = sync.CheckCache(self.r, self.path)
        self.assertEqual(len([k for k in checks.byte_cache.entries if k.startswith("gz:")]), 4)
        with patch_both("decompress", mock.Mock(side_effect=AssertionError("decompressed again"))), \
                patch_both("prefix_digests", mock.Mock(side_effect=AssertionError("hashed again"))):
            self.assertEqual(self.check(m, checks), first)
        self.assertEqual(sync.CheckCache(self.r, self.path, trusted=False).byte_cache.entries, {})
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(checks.byte_cache.path.stat().st_mode & 0o777, 0o600)

    def snapshot_file(self, name, content):
        path = Path(self.tmp.name) / name
        path.write_bytes(gzip.compress(content, mtime=0))
        return path

    def test_only_the_changed_file_is_identified_again(self):
        left = self.snapshot_file("left.gz", b"one")
        right = self.snapshot_file("right.gz", b"two")
        checks = sync.CheckCache(self.r, self.path)
        for path in (left, right):
            checks.digest(path)
        checks.save()
        self.snapshot_file("new.gz", b"six").replace(right)
        reopened = sync.CheckCache(self.r, self.path)
        with mock.patch.object(hashlib, "file_digest", wraps=hashlib.file_digest) as digest:
            for path, data in ((left, b"one"), (right, b"six"), (right, b"six")):
                self.assertEqual(reopened.digest(path), (sync.sha256(data), len(data)))
        self.assertEqual([Path(call.args[0].name) for call in digest.call_args_list], [right])
        right.unlink()
        self.assertIsNone(reopened.digest(right))

    def test_a_replacement_during_identification_records_neither_file(self):
        path = self.snapshot_file("log.gz", b"one")
        replacement = self.snapshot_file("replacement.gz", b"two")
        checks = sync.CheckCache(self.r, self.path)
        file_digest = hashlib.file_digest

        def replace_after_hash(stream, algorithm):
            result = file_digest(stream, algorithm)
            replacement.replace(path)
            return result

        with mock.patch.object(hashlib, "file_digest", replace_after_hash), self.assertRaisesRegex(OSError, "changed during"):
            checks.digest(path)
        self.assertEqual(checks.byte_cache.entries, {})
        checks.save()
        reopened = sync.CheckCache(self.r, self.path)
        self.assertEqual(reopened.byte_cache.entries, {})
        self.assertEqual(reopened.digest(path), (sync.sha256(b"two"), 3))

    def test_an_older_verifier_finishing_late_keeps_both_versions_warm(self):
        path = self.snapshot_file("shared.gz", b"sample")
        first = sync.CheckCache(self.r, self.path)
        first.digest(path)
        first.save()
        with mock.patch.object(verified_bytes, "BYTE_FORMAT", "next-verifier"):
            second = sync.CheckCache(self.r, self.path)
            with mock.patch.object(verified_bytes, "gz_digest", wraps=verified_bytes.gz_digest) as read:
                second.digest(path)
                second.save()
                first.save()
                sync.CheckCache(self.r, self.path).digest(path)
                self.assertEqual(read.call_count, 1)
        with mock.patch.object(verified_bytes, "gz_digest", side_effect=AssertionError("lost the first verifier's record")):
            self.assertEqual(sync.CheckCache(self.r, self.path).digest(path), (sync.sha256(b"sample"), 6))

    def test_legacy_content_needs_a_fresh_device_identity(self):
        path = self.snapshot_file("legacy:copy.gz", b"one")
        stored, st = sync.sha256(path.read_bytes()), path.stat()
        old = sync.LocalCache(self.path, sync.sha256(b"a different legacy policy"))
        old_mark = f"stat:{path}:{st.st_size}:{st.st_mtime_ns}:{st.st_ctime_ns}:{st.st_ino}"
        old.entries = {old_mark: stored, "gz:" + stored: {"sha256": sync.sha256(b"one"), "bytes": 3},
                       "gz:" + sync.sha256(b"bad row"): {"sha256": "truncated", "bytes": 3},
                       "prefixes:old": {"1": "old"}, "metrics:old": {"same": False}}
        old.save()
        checks = sync.CheckCache(self.r, self.path)
        self.assertEqual(checks.entries, {})
        self.assertEqual(checks.byte_cache.entries, {})
        with mock.patch.object(hashlib, "file_digest", wraps=hashlib.file_digest) as digest, \
                mock.patch.object(verified_bytes, "gz_digest", wraps=verified_bytes.gz_digest) as inflate:
            self.assertEqual(checks.digest(path), (sync.sha256(b"one"), 3))
            digest.assert_called_once()
            inflate.assert_called_once()
            same_inode_elsewhere = mock.Mock(st_dev=st.st_dev + 1, st_ino=st.st_ino, st_size=st.st_size,
                                            st_mtime_ns=st.st_mtime_ns, st_ctime_ns=st.st_ctime_ns)
            self.assertIsNone(checks.byte_cache.by_identity(redactor.stat_key(path, same_inode_elsewhere)))
            checks.save()
            old.save()  # the old tool can finish after migration
            self.assertEqual(sync.CheckCache(self.r, self.path).digest(path), (sync.sha256(b"one"), 3))
            digest.assert_called_once()
        with mock.patch.object(verified_bytes, "BYTE_FORMAT", "incompatible/v2"):
            self.assertEqual(sync.CheckCache(self.r, self.path).byte_cache.entries, {})

    def test_unknown_formats_and_malformed_byte_records_are_cold_misses(self):
        path = self.snapshot_file("log.gz", b"one")
        mark = redactor.stat_key(path, path.stat())
        stored, actual = sync.sha256(path.read_bytes()), sync.sha256(b"one")
        cache_file = sync.CheckCache(self.r, self.path).byte_cache.path
        def record(version, identity, row):
            return json.dumps({"fingerprint": version, "entries": {mark: identity, "gz:" + stored: row}})

        for invalid in ("{", "[]", '{"entries":null}', record("future format", stored, {"sha256": actual, "bytes": 3}),
                        record(redactor.BYTE_FORMAT, [], {}), record(redactor.BYTE_FORMAT, stored, None),
                        record(redactor.BYTE_FORMAT, stored, {"sha256": "truncated", "bytes": 3}),
                        *(record(redactor.BYTE_FORMAT, stored, {"sha256": actual, "bytes": n}) for n in (-1, True, "3"))):
            with self.subTest(invalid=invalid):
                cache_file.write_text(invalid)
                checks = sync.CheckCache(self.r, self.path)
                with mock.patch.object(verified_bytes, "gz_digest", wraps=verified_bytes.gz_digest) as inflate:
                    self.assertEqual(checks.digest(path), (actual, 3))
                    inflate.assert_called_once()
                checks.save()
                self.assertEqual(sync.CheckCache(self.r, self.path).byte_cache.by_identity(mark)[0], stored)

    def test_stale_writers_keep_other_workspaces_snapshots_and_prefix_lengths(self):
        left = self.snapshot_file("first:workspace.gz", b"first log")
        right = self.snapshot_file("second.gz", b"other log")
        first = sync.CheckCache(self.r, self.path)
        second = sync.CheckCache(self.r, self.path)
        sha = first.snapshot(left)[0]
        first.prefix_digests(sha, lambda: b"first log", {2})
        second.snapshot(right)
        first.save()
        with mock.patch.dict(sync.perf.counters, clear=True):
            second.save()
            self.assertEqual(sync.perf.counters["check cache entries kept from other runs"], 3)
        warm = sync.CheckCache(self.r, self.path)
        self.assertIsNone(warm.snapshot(left)[2])
        self.assertIsNone(warm.snapshot(right)[2])
        fail = mock.Mock(side_effect=AssertionError("hashed a retained prefix again"))
        self.assertEqual(warm.prefix_digests(sha, fail, {2}), {2: sync.sha256(b"fi")})

        # Two checks can also learn different prefix lengths for the same log.
        warm.prefix_digests(sha, lambda: b"first log", {4})
        second.prefix_digests(sha, lambda: b"first log", {6})
        warm.save()
        second.save()
        saved = sync.CheckCache(self.r, self.path)
        self.assertEqual(saved.prefix_digests(sha, fail, {2, 4, 6}),
                         {n: sync.sha256(b"first log"[:n]) for n in (2, 4, 6)})

    def test_a_waiting_save_reads_the_previous_writers_atomic_replacement_under_the_lock(self):
        import fcntl
        from concurrent.futures import ThreadPoolExecutor

        first = sync.CheckCache(self.r, self.path)
        later = sync.CheckCache(self.r, self.path)
        first.snapshot(self.snapshot_file("first.gz", b"first"))
        later.snapshot(self.snapshot_file("later.gz", b"later"))
        attempted = threading.Event()
        flock = fcntl.flock

        def acquire(fd, mode):
            self.assertEqual(mode, fcntl.LOCK_EX)
            attempted.set()
            return flock(fd, mode)

        with ThreadPoolExecutor(max_workers=1) as pool:
            path = first.byte_cache.path
            with path.with_name(path.name + ".lock").open("a") as writer:
                flock(writer, fcntl.LOCK_EX)
                with mock.patch.object(fcntl, "flock", acquire):
                    pending = pool.submit(later.save)
                    self.assertTrue(attempted.wait(timeout=5))
                sync.atomic_write(path, json.dumps({"fingerprint": redactor.BYTE_FORMAT, "entries": first.byte_cache.entries}), private=True)
            pending.result(timeout=5)
        self.assertEqual(sync.CheckCache(self.r, self.path).byte_cache.entries, first.byte_cache.entries | later.byte_cache.entries)

    def test_save_prunes_missing_and_replaced_stats_and_only_unreachable_content(self):
        first = self.snapshot_file("first.gz", b"shared")
        shared = self.snapshot_file("another:copy.gz", b"shared")
        gone = self.snapshot_file("gone.gz", b"unused")
        initial = sync.CheckCache(self.r, self.path)
        for path in (first, shared, gone):
            sha, _, _, _ = initial.snapshot(path)
            initial.prefix_digests(sha, lambda path=path: gzip.decompress(path.read_bytes()), {2})
        initial.put("metrics:old", {"same": True})
        initial.save()
        first.unlink()
        gone.write_bytes(gzip.compress(b"replacement bytes", mtime=0))

        partial = sync.CheckCache(self.r, self.path)
        partial.put("metrics:new", {"same": True})
        with mock.patch.dict(sync.perf.counters, clear=True):
            partial.save()
            self.assertEqual(sync.perf.counters["check cache entries pruned at save"], 5)
        saved = sync.CheckCache(self.r, self.path)
        self.assertEqual(set(saved.byte_cache.entries), {redactor.stat_key(shared, shared.stat()), "gz:" + sync.sha256(shared.read_bytes())})
        self.assertEqual(set(saved.entries), {"prefixes:" + sync.sha256(b"shared"), "metrics:new"})
        saved.save(keep={"metrics:new"})
        self.assertIn("metrics:new", sync.CheckCache(self.r, self.path).entries)
        saved.save()
        self.assertNotIn("metrics:new", sync.CheckCache(self.r, self.path).entries)

    def test_save_does_not_merge_another_fingerprint(self):
        left = self.snapshot_file("left.gz", b"one")
        right = self.snapshot_file("right.gz", b"two")
        current = sync.CheckCache(self.r, self.path)
        current.snapshot(right)
        current.put("metrics:right", {"same": True})
        with mock.patch.object(self.r, "fingerprint", return_value="other-policy"):
            other = sync.CheckCache(self.r, self.path)
            other.snapshot(left)
            other.put("metrics:left", {"same": False})
            other.save()
        current.save()
        self.assertEqual(sync.CheckCache(self.r, self.path).entries, {"metrics:right": {"same": True}})
        legacy = sync.LocalCache(self.path, "old-writer")
        legacy.entries["metrics:legacy"] = {"same": True}
        legacy.save()
        saved = sync.CheckCache(self.r, self.path)
        self.assertEqual(saved.entries, {})
        with mock.patch.object(hashlib, "file_digest", side_effect=AssertionError("rehashed after a competing save")):
            self.assertEqual(saved.digest(left), (sync.sha256(b"one"), 3))
            self.assertEqual(saved.digest(right), (sync.sha256(b"two"), 3))

    def test_full_check_recomputes_and_saves_only_fresh_results(self):
        left = self.snapshot_file("left.gz", b"one")
        right = self.snapshot_file("right.gz", b"two")
        original = sync.CheckCache(self.r, self.path)
        original.snapshot(left)
        original.snapshot(right)
        original.save()
        full = sync.CheckCache(self.r, self.path, trusted=False)
        self.assertEqual(full.byte_cache.entries, {})
        self.assertEqual(full.snapshot(left)[2], b"one")
        with mock.patch.object(sync.perf, "count") as count:
            full.save()
            count.assert_any_call("check cache entries pruned at save", 2)
        saved = sync.CheckCache(self.r, self.path)
        self.assertEqual(saved.byte_cache.entries, full.byte_cache.entries)
        partial = sync.CheckCache(self.r, self.path, trusted=False)
        self.assertEqual(partial.snapshot(left)[2], b"one")
        saved.snapshot(right)
        saved.save()
        partial.save(keep=set(partial.entries))  # a full preview also asks to keep the other check's results
        self.assertEqual(sync.CheckCache(self.r, self.path).byte_cache.entries, saved.byte_cache.entries)

    def test_bytes_rewritten_in_place_under_their_old_time_are_not_taken_for_the_bytes_seen_before(self):
        """VF-101 item 9: a snapshot seen before was recognised by its path, size, modification time and inode, so
        a file rewritten in place and given its old time back kept the digest of what it used to hold, and `check`
        vouched for bytes it had not read. The change time, which no `touch` sets, is part of what it is known by."""
        m, shas = self.session()
        checks = sync.CheckCache(self.r, self.path)
        path = sync.log_path("s1", shas[0])
        one, two = b'{"made": "up", "n": 1}\n', b'{"made": "up", "n": 2}\n'
        path.write_bytes(gzip.compress(one, compresslevel=0, mtime=0))
        before = path.stat()
        self.assertEqual(checks.snapshot(path)[:2], (sync.sha256(one), len(one)))
        self.assertEqual(checks.snapshot(path)[2], None)  # known by its stat: not decompressed again
        time.sleep(0.05)  # the system's clock for change times moves in steps of a few milliseconds
        with open(path, "r+b") as f:
            f.write(gzip.compress(two, compresslevel=0, mtime=0))
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
        after = path.stat()
        self.assertEqual((after.st_size, after.st_mtime_ns, after.st_ino), (before.st_size, before.st_mtime_ns, before.st_ino))
        self.assertEqual(checks.snapshot(path)[:2], (sync.sha256(two), len(two)))
        self.assertEqual(checks.digest(path), (sync.sha256(two), len(two)))
        self.assertEqual(sync.stored_digest(checks, path), sync.sha256(two))

    def test_changed_bytes_are_verified_by_what_they_hold(self):
        m, shas = self.session()
        checks = sync.CheckCache(self.r, self.path)
        self.check(m, checks)
        # the same content compressed differently: its name still holds
        data = gzip.decompress(sync.log_path("s1", shas[0]).read_bytes())
        sync.log_path("s1", shas[0]).write_bytes(gzip.compress(data, compresslevel=1, mtime=7))
        self.assertEqual(self.check(m, checks), self.check(m, None))
        # other content under the name: an error, and the prefix check compares its bytes
        sync.log_path("s1", shas[1]).write_bytes(gzip.compress(b'{"other":1}\n'))
        found = self.check(m, checks)
        self.assertEqual(found, self.check(m, None))
        self.assertIn(f"s1: log {shas[1][:12]} content does not match its name", found[0])
        self.assertIn("s1: 2 older log(s) are not a prefix of the current log, as after a redaction policy change", found[2])
        # a current log rewritten under its name: its prefixes are worked out for what it holds
        sync.log_path("s1", shas[2]).write_bytes(gzip.compress(data + b'{"more":1}\n'))
        found = self.check(m, checks)
        self.assertEqual(found, self.check(m, None))
        self.assertIn(f"s1: log {shas[2][:12]} content does not match its name", found[0])

    def test_metrics_of_a_session_traced_in_another_workspace_follow_the_prices(self):
        m, shas = self.session()
        m["logs"] = {sha: sync.log_info("s1", sha) for sha in shas}
        sync.manifest_path("s1").write_text(json.dumps(m))
        sync.metrics_path("s1").write_text("old prices\n")
        rendered = mock.Mock(side_effect=lambda sid, m, entries, redact: f"{len(entries)} entries, {sync.PRICING.read_text()}\n")
        states = redactor.LocalCache(None, "made-up fingerprint")
        with mock.patch.object(sync, "session_metrics", rendered), mock.patch("sys.stdout", io.StringIO()):
            self.assertEqual(sync.refresh_metrics({"s1"}, self.r, states), 0)  # its transcript is here: sync processes it
            self.assertEqual(rendered.call_count, 0)
            self.assertEqual(sync.refresh_metrics({"other"}, self.r, states), 1)
            self.assertEqual(sync.metrics_path("s1").read_text(), f"6 entries, {sync.PRICING.read_text()}\n")
            self.assertEqual(sync.refresh_metrics(set(), self.r, states), 0)  # the same logs: not read again
            self.assertEqual(rendered.call_count, 1)
            # new prices empty the sync cache (its fingerprint covers them): recomputed under them
            sync.PRICING.write_text(json.dumps({"models": {"made-up": {}}}))
            self.assertEqual(sync.refresh_metrics(set(), self.r, redactor.LocalCache(None, "another")), 1)
            self.assertIn("made-up", sync.metrics_path("s1").read_text())
            # a log not stored here: the file is left as it is
            sync.log_path("s1", shas[2]).unlink()
            sync.metrics_path("s1").write_text("kept\n")
            with self.assertRaisesRegex(sync.TraceInputError, f"metrics rendering requires log {shas[2]}"):
                sync.refresh_metrics(set(), self.r, redactor.LocalCache(None, "a third"))
            self.assertEqual(sync.metrics_path("s1").read_text(), "kept\n")

    def test_a_file_that_holds_its_per_call_tables_is_rewritten_without_them_and_the_rows_are_built_again(self):
        import metrics
        from test_metrics import at, prompt, reply, usage
        entries = [prompt(at(0), "go"), reply(at(0, 1), "a", usage(output=10)), reply(at(0, 5), "b", usage(read=700, output=20))]
        data = "".join(json.dumps(e) + "\n" for e in entries).encode()
        sha = sync.store_log("s1", data)["sha256"]
        m = {"schema": sync.SCHEMA, "session_id": "s1", "log": {"sha256": sha}, "subagents": [], "commits": [], "logs": {sha: {}}}
        whole = sync.whole_metrics("s1", m, sync.log_entries(data), self.r)
        m["stats"] = {"usage": {"input_tokens": whole["totals"]["input_tokens"], "output_tokens": whole["totals"]["output_tokens"],
                                "cache_read_input_tokens": whole["totals"]["cache_read_tokens"],
                                "cache_creation_input_tokens": whole["totals"]["cache_write_tokens"]}}
        sync.manifest_path("s1").write_text(json.dumps(m))
        sync.metrics_path("s1").write_text(metrics.dumps(whole))  # as every session's file was until 2026-11-21
        problems = lambda rendered: sync.metrics_problems("s1", m, data, self.r, rendered=rendered)[0]
        self.assertEqual(problems(False), [])                     # between two renderings it is read as it is
        self.assertEqual(problems(True), ["s1: metrics.json still holds its per-call tables (run sync)"])
        with mock.patch("sys.stdout", io.StringIO()):
            self.assertEqual((sync.bound_metrics(), sync.bound_metrics()), (1, 0))  # no log is read for it
        self.assertEqual(sync.metrics_path("s1").read_text(), sync.session_metrics("s1", m, sync.log_entries(data), self.r))
        self.assertEqual(problems(True), [])
        file = json.loads(sync.metrics_path("s1").read_text())
        self.assertEqual((file["schema"], file["events"]["calls"], "calls" in file), (metrics.SCHEMA, 2, False))

        def events(*args):
            with mock.patch.object(sync, "Redactor", return_value=self.r), mock.patch("sys.stdout", io.StringIO()) as out, \
                    mock.patch("sys.stderr", out):
                return sync.cmd_events(["s1", *args]), out.getvalue()
        rows = Path(self.tmp.name) / "rows.json"
        code, said = events("--to", str(rows))
        self.assertEqual((code, "the text metrics.json names" in said, "NOT" in said), (0, True, False))
        self.assertEqual(hashlib.sha256(rows.read_bytes()).hexdigest(), file["events"]["sha256"])
        self.assertEqual(json.loads(rows.read_text())["calls"], whole["calls"])
        stored = sync.log_path("s1", sha).read_bytes()            # the log is not here: nothing to build from, said so
        sync.log_path("s1", sha).unlink()
        code, said = events()
        self.assertEqual((code, "has no verified copy" in said), (1, True))
        m["logs"][sha]["url"] = sync.log_url("s1", sha)  # published: read there, and checked
        sync.manifest_path("s1").write_text(json.dumps(m))
        with mock.patch.object(sync.served_logs, "fetch_gzip", return_value=stored) as fetched:
            self.assertEqual(events()[0], 0)
        self.assertEqual(fetched.call_args[0], (m["logs"][sha]["url"],))
        with mock.patch.object(sync.served_logs, "fetch_gzip", return_value=gzip.compress(data + b"{}\n")):
            code, said = events()
        self.assertEqual((code, "has no verified copy" in said), (1, True))
        sync.log_path("s1", sha).write_bytes(stored)
        sync.PRICING.write_text(json.dumps({"models": {"m-a": {"input": 10, "output": 50, "cache_read": 1, "cache_write_5m": 12.5,
                                                               "cache_write_1h": 20}}}))  # another price list: other rows
        code, said = events()
        self.assertEqual((code, "NOT the text metrics.json names" in said), (1, True))
        self.assertEqual(events("--to")[0], 2)

    def test_metrics_are_compared_again_when_an_input_changes(self):
        m, shas = self.session()
        m["logs"] = {sha: sync.log_info("s1", sha) for sha in shas}
        m["stats"]["usage"] = dict.fromkeys(("input_tokens", "output_tokens", "cache_read_input_tokens",
                                             "cache_creation_input_tokens"), 0)
        sync.metrics_path("s1").write_text("{}")
        checks = sync.CheckCache(self.r, self.path)
        rendered = mock.Mock(return_value="{}")
        content = lambda: gzip.decompress(sync.log_path("s1", shas[2]).read_bytes())
        def problems(logs, text=None):
            if text is not None:
                sync.metrics_path("s1").write_text(text)
            with mock.patch.object(sync, "session_metrics", rendered):
                return sync.metrics_problems("s1", m, content, self.r, checks, logs)
        self.assertEqual(problems([shas[2]]), problems([shas[2]]))
        self.assertEqual(rendered.call_count, 1)
        for changed in ([shas[1]], [shas[2], None]):
            problems(changed)
        self.assertEqual(rendered.call_count, 3)
        found = problems([shas[2]], '{"a": 1}')
        self.assertEqual(rendered.call_count, 4)
        self.assertIn("s1: metrics.json does not match the log and manifest (run sync)", found[0])
        sync.PRICING.write_text(json.dumps({"models": {"x": {}}}))
        problems([shas[2]])
        m["stats"]["usage"]["input_tokens"] = 1
        problems([shas[2]])
        self.assertEqual(rendered.call_count, 6)
        with mock.patch.object(sync, "tools_digest", return_value="made-up other tools"):  # sync.py or metrics.py edited
            problems([shas[2]])
        self.assertEqual(rendered.call_count, 7)
        problems([shas[2]], "{}")
        self.assertEqual(rendered.call_count, 8)
        problems([shas[2]])
        self.assertEqual(rendered.call_count, 8)

    @cost("tool")
    def test_tree_files_are_what_jj_file_show_prints(self):
        with mock.patch.object(sync, "REPO", Path(sync.__file__).resolve().parents[2]):
            if not sync.has_jj():
                self.skipTest("no jj")
            commits = [c["commit_id"] for c in sync.jj_commits("::@- & ~root()")[:40:8]]
            wanted = [(c, p) for c in commits for p in
                      ("llm-dlc/README.md", "llm-dlc/loops/java-foundation-starter.zip", "no/such/file", "llm-dlc")]
            wanted.append(("0" * 40, "llm-dlc/README.md"))
            found = sync.tree_files(wanted)
            for c, p in wanted:
                # jj emits the concatenated contents of a directory; tree_files looks up blobs.
                expected = None
                if p != "llm-dlc":
                    r = subprocess.run([sync.JJ, "--ignore-working-copy", "file", "show", "-r", c, p],
                                       cwd=sync.REPO, capture_output=True, timeout=60)
                    if r.returncode == 0:
                        expected = r.stdout
                self.assertEqual(found[c, p], expected, (c, p))
            # Reduced as it is read: a caller that needs one fact of each file is given that, and never the file.
            seen = []
            reduced = sync.tree_files(wanted, reduce=lambda data: seen.append(len(data)) or len(data))
            self.assertEqual(reduced, {key: None if data is None else len(data) for key, data in found.items()})
            self.assertEqual(len(seen), sum(data is not None for data in found.values()))


FINGERPRINTS = """
import sys
sys.path.insert(0, sys.argv[1])
import redactor, sync
print(redactor.Redactor(([], "qzuser"), {}).fingerprint(), sync.tools_digest())
"""


class ReviewShow(unittest.TestCase):
    """`review show` reads the texts of the sessions a finding is in, and leaves every other stored log compressed."""

    def test_only_the_findings_sessions_are_read(self):
        value = "203.0." + "113.77"
        found = {"f" * 64: {"level": "warn", "kind": "public-ip", "count": 1, "masked": "203…77", "where": {"aaaaaaaa"},
                            "value": value}}
        opened = []

        def stored(name):
            def content():
                opened.append(name)
                return f"a line that names {value} once\n".encode()
            return content
        targets = [("aaaaaaaa-1111", "aaaaaaaa-1111", "sha1", stored("in the finding's session"), 40),
                   ("bbbbbbbb-2222", "bbbbbbbb-2222", "sha2", stored("another session's log"), 40)]
        out = io.StringIO()
        with mock.patch.object(sync, "Redactor", MadeUpRedactor), \
                mock.patch.object(sync, "open_findings", return_value=found), \
                mock.patch.object(sync, "preview_caches", return_value=(None, None, None)), \
                mock.patch.object(sync, "scan_targets", return_value=iter(targets)), contextlib.redirect_stdout(out):
            self.assertEqual(sync.show_finding("ffff"), 0)
        self.assertEqual(opened, ["in the finding's session"])
        self.assertIn("×1", out.getvalue().splitlines()[1])
        self.assertNotIn(value, out.getvalue())

    def test_a_redacted_value_is_shown_by_the_words_around_its_marker_and_never_by_its_value(self):
        value, other = "203.0." + "113.77", "203.0." + "113.78"
        fid = "ab" * 16
        marker = redaction_rules.marker("public-ip", fid)
        found = {fid: {"level": "redacted", "kind": "public-ip", "count": 2, "masked": sync._mask(value), "where": {"aaaaaaaa"}, "value": value}}
        text = f"section {marker} of the standard, beside {other}\nsection {marker} of the standard, beside {other}\n".encode()
        out = io.StringIO()
        with mock.patch.object(sync, "Redactor", MadeUpRedactor), mock.patch.object(sync, "open_findings", return_value=found), \
                mock.patch.object(sync, "preview_caches", return_value=(None, None, None)), \
                mock.patch.object(sync, "scan_targets", return_value=iter([("aaaaaaaa-1111", "aaaaaaaa-1111", "sha1", text, len(text))])), \
                mock.patch.object(sync, "person_at_terminal", return_value=False), contextlib.redirect_stdout(out):
            self.assertEqual(sync.show_finding(fid[:16]), 0)
        self.assertIn(f"×2  section {marker} of the standard, beside {sync._mask(other)}", out.getvalue())
        self.assertNotIn(value, out.getvalue())
        self.assertNotIn(other, out.getvalue())  # another value on the line is masked, as ever
        # An agent's session is a log: no part of a value the logs hold a marker for is printed into one, its mask included.
        self.assertIn(sync.NOT_SHOWN, out.getvalue())
        self.assertNotIn(sync._mask(value), out.getvalue())
        row = found[fid]
        with mock.patch.object(sync, "person_at_terminal", return_value=True):
            self.assertEqual(sync.shown_mask(row), sync._mask(value))  # a person's terminal shows it masked
        with mock.patch.object(sync, "person_at_terminal", return_value=False):
            self.assertEqual(sync.shown_mask({**row, "level": "warn"}), sync._mask(value))  # a value that stands in a log is masked, as ever
            self.assertEqual(sync.shown_mask({**row, "masked": sync.NOT_HELD}), sync.NOT_HELD)
        with mock.patch.object(sync, "in_agent_session", return_value=False), mock.patch("sys.stdout", io.StringIO()):
            self.assertEqual(sync.shown_mask(row), sync.NOT_SHOWN)  # no agent's mark, and no terminal either: a pipe gets none


class Fingerprints(unittest.TestCase):
    """The transcript, scan and check caches are keyed on redactor.py and the rules, not on the rest
    of sync.py, which is safe only while redactor.py runs nothing from sync.py or metrics.py."""

    TOOLS = Path(__file__).resolve().parent

    @cost("tool")
    def test_two_running_scanners_keep_the_identity_they_loaded(self):
        snippet = (
            "import json,sys; import redactor,verified_bytes; "
            "r=redactor.Redactor(([], 'fixture'),{}); "
            "print(json.dumps([r.fingerprint(),verified_bytes.BYTE_FORMAT]),flush=True); "
            "sys.stdin.readline(); import detections; "
            "print(json.dumps([detections.loaded_fingerprint(r),verified_bytes.BYTE_FORMAT]),flush=True)"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("redactor", "redaction_rules", "detections", "verified_bytes", "cache_files", "measure",
                         "repo_context", "policy_client"):
                shutil.copyfile(self.TOOLS / (name + ".py"), root / (name + ".py"))
            def start():
                return subprocess.Popen([sys.executable, "-B", "-c", snippet], cwd=root,
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            with start() as old:
                a = json.loads(old.stdout.readline())
                with (root / "verified_bytes.py").open("a") as f:
                    f.write("\nVERIFIER_REVISION = 2\n")
                with start() as verifier:
                    b = json.loads(verifier.stdout.readline())
                    self.assertEqual(a[0], b[0])
                    self.assertNotEqual(a[1], b[1])
                    with (root / "detections.py").open("a") as f:
                        f.write("\nFINDING_REVISION = 2\n")
                    with start() as finding:
                        c = json.loads(finding.stdout.readline())
                        self.assertNotEqual(b[0], c[0])
                        self.assertEqual(b[1], c[1])
                        self.assertEqual(json.loads(finding.communicate("\n")[0]), c)
                    self.assertEqual(json.loads(verifier.communicate("\n")[0]), b)
                self.assertEqual(json.loads(old.communicate("\n")[0]), a)
    SOURCES = ("sync.py", "redactor.py", "cache_files.py", "verified_bytes.py", "redaction_rules.py", "measure.py", "metrics.py", "loop_stats.py",
               "trace_uploader.py", "trace_literals.py", "trace_publisher.py", "session_table.py", "trace_publication.py", "repo_context.py", "git_objects.py", "served_logs.py", "trace_store.py", "decisions_store.py", "sync_interfaces.py", "decisions.py", "codex_rollout.py", "agy_transcript.py", "transfers.py", "transfer_budget.py", "artifacts.py", "policy_client.py", "detections.py")

    def imports(self, name: str) -> set[str]:
        tree = ast.parse((self.TOOLS / name).read_text())
        found = set()
        for node in ast.walk(tree):  # anywhere in the file, inside functions too
            if isinstance(node, ast.Import):
                found |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                found.add((node.module or "").split(".")[0] if not node.level else ".")
            elif isinstance(node, ast.Call) and getattr(node.func, "id", None) == "__import__":
                found.add("__import__")
        return found

    def test_redactor_runs_nothing_from_sync_or_metrics(self):
        allowed = set(sys.stdlib_module_names) | {"__future__"}
        self.assertEqual(self.imports("redactor.py") - allowed, {"redaction_rules", "measure", "cache_files", "verified_bytes", "detections"})
        self.assertEqual(self.imports("repo_context.py") - allowed, {"redactor", "measure"})
        self.assertEqual(self.imports("git_objects.py") - allowed, {"measure"})
        self.assertEqual(self.imports("served_logs.py") - allowed, {"measure", "transfer_budget"})
        self.assertEqual(self.imports("trace_store.py") - allowed, set())
        self.assertEqual(self.imports("decisions_store.py") - allowed, {"measure", "repo_context", "redactor", "redaction_rules"})
        self.assertEqual(self.imports("sync_interfaces.py") - allowed, set())
        self.assertEqual(self.imports("measure.py") - allowed, set())
        self.assertEqual(self.imports("redaction_rules.py") - allowed, set())
        self.assertEqual({p.name for p in redactor.FINGERPRINTED}, {"redaction_rules.py", "redactor.py", "detections.py", "cache_files.py"})
        self.assertEqual(sync.ScanCache(MadeUpRedactor(), path=None).fingerprint, MadeUpRedactor().fingerprint())
        self.assertEqual(sync.CheckCache(MadeUpRedactor(), path=None).fingerprint, MadeUpRedactor().fingerprint())
        self.assertEqual(sync.transcript_cache(MadeUpRedactor()).fingerprint, MadeUpRedactor().fingerprint())

    def test_the_trace_commands_bind_only_their_declared_services(self):
        import inspect
        import importlib
        import sync_interfaces
        from typing import get_type_hints

        bound = sync.services()
        contract = get_type_hints(sync_interfaces.Services)
        self.assertEqual(set(contract), {"repo", "state", "traces", "decisions", "operations"})
        for name, declaration in contract.items():
            service = getattr(bound, name)
            self.assertIs(type(service), declaration)
            self.assertEqual(vars(service).keys(), get_type_hints(declaration).keys())
        with mock.patch.object(sync, "STATE", self.TOOLS), mock.patch.object(sync, "Redactor") as factory:
            rebound = sync.services()
            self.assertEqual(rebound.state.STATE, self.TOOLS)
            self.assertIs(rebound.state.Redactor, factory)
        # A publisher using a stand-in resolves bytes through that same invocation.
        from dataclasses import replace
        with mock.patch.object(sync, "services", side_effect=AssertionError("rebound the reader")):
            where = mock.Mock(return_value=self.TOOLS / "stand-in.gz")
            invocation = replace(bound, traces=replace(bound.traces, log_path=where))
            reader = invocation.traces.trace_reader(bound=invocation)
            self.assertEqual(reader.paths("s1", "a" * 64)[0], self.TOOLS / "stand-in.gz")
            where.assert_called_once_with("s1", "a" * 64)
        modules = ["checkpoint", "delegation", "promotion", "promotion_records", "rehearsal"]
        modules += ["sync_commands." + p.stem for p in (self.TOOLS / "sync_commands").glob("*.py") if p.stem != "__init__"]
        for name in modules:
            self.assertNotIn("sync", self.imports(name.replace(".", "/") + ".py"), name)
            if name.startswith("sync_commands."):
                handler = importlib.import_module(name).run
                self.assertIs(get_type_hints(handler)["services"], sync_interfaces.Services)
                self.assertFalse(any(p.kind == p.KEYWORD_ONLY for p in inspect.signature(handler).parameters.values()))

    def test_a_read_only_command_covers_prebound_jj_and_worker_calls_and_restores_the_original(self):
        from concurrent.futures import ThreadPoolExecutor

        with mock.patch.object(sync, "jj") as original:
            checkpoint = sync.services().repo
            with self.assertRaisesRegex(RuntimeError, "sample failure"):
                with checkpoint.read_only_jj():
                    with checkpoint.read_only_jj():
                        checkpoint.jj("--ignore-working-copy", "log")
                    with ThreadPoolExecutor(max_workers=1) as pool:
                        pool.submit(sync.jj, "file", "show").result()
                    raise RuntimeError("sample failure")
            checkpoint.jj("status")
            self.assertIs(sync.jj, original)
            self.assertEqual(original.call_args_list, [mock.call("--ignore-working-copy", "log"),
                                                       mock.call("--ignore-working-copy", "file", "show"), mock.call("status")])

    def fingerprints(self, edited: str | None) -> tuple[str, str]:
        with tempfile.TemporaryDirectory() as d:
            shutil.copytree(self.TOOLS / "sync_commands", Path(d) / "sync_commands")
            for name in self.SOURCES:
                shutil.copy(self.TOOLS / name, d)
            if edited:
                with open(Path(d) / edited, "a") as f:
                    f.write("\n# a made-up edit\n")
            out = subprocess.run([sys.executable, "-I", "-c", FINGERPRINTS, d], capture_output=True, text=True, check=True)
        return tuple(out.stdout.split())

    @cost("tool")
    def test_an_edit_to_sync_keeps_the_content_caches_and_drops_what_depends_on_it(self):
        before = self.fingerprints(None)
        self.assertEqual(self.fingerprints(None), before)  # by content, not by path
        for edited, redactor_changes, tools_change in (("sync.py", False, True), ("sync_commands/scan.py", False, True), ("metrics.py", False, True),
                                                     *((name + ".py", False, True) for name in ("agy_transcript", "repo_context", "git_objects", "served_logs",
                                                                                              "trace_store", "decisions_store", "sync_interfaces", "trace_publisher", "session_table", "trace_uploader", "trace_literals")),
                                                       ("measure.py", False, False), ("verified_bytes.py", False, False), ("redactor.py", True, False),
                                                       ("redaction_rules.py", True, False)):
            after = self.fingerprints(edited)
            self.assertEqual((after[0] != before[0], after[1] != before[1]), (redactor_changes, tools_change), edited)

    def test_the_sync_cache_does_not_depend_on_the_allow_list(self):
        # process() redacts by the rules alone; an allow-list entry only filters what check reports.
        r = MadeUpRedactor()
        with tempfile.TemporaryDirectory() as d, mock.patch.object(sync, "ALLOWLIST", Path(d) / "allowlist.json"), \
                mock.patch.object(sync, "repo_web_url", return_value=None), mock.patch.object(sync, "has_jj", return_value=False):
            first = sync.sync_cache(r).fingerprint
            sync.ALLOWLIST.write_text('{"schema": "llm-trace-allowlist/v1", "entries": {"made-up": {"status": "proposed"}}}')
            self.assertEqual(sync.sync_cache(r).fingerprint, first)

    def test_the_sync_cache_depends_on_the_rest_of_the_tools(self):
        r = MadeUpRedactor()
        with mock.patch.object(sync, "repo_web_url", return_value=None), mock.patch.object(sync, "has_jj", return_value=False):
            first = sync.sync_cache(r).fingerprint
            with mock.patch.object(sync, "tools_digest", return_value="made-up other tools"):
                self.assertNotEqual(sync.sync_cache(r).fingerprint, first)


class SyncFixture(unittest.TestCase):
    """Two made-up sessions in a made-up project folder, and sync.py pointed at a repository of its own."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.src = root / "projects"
        self.src.mkdir()
        self.patches = [mock.patch.object(sync, "REPO", root / "repo"),
                        mock.patch.object(sync, "TRACES", root / "repo" / "traces"),
                        mock.patch.object(sync, "SESSION_NOTES", root / "notes"),
                        mock.patch.object(sync, "LOOP_SUMMARIES", root / "repo" / "loop-summaries"),
                        mock.patch.object(sync, "claude_project_dir", return_value=self.src),
                        mock.patch.object(sync, "Redactor", MadeUpRedactor),
                        mock.patch.object(sync, "write_index"),
                        mock.patch.dict(sync.os.environ, {"CLAUDE_CODE_SESSION_ID": "", "CODEX_THREAD_ID": "", "ANTIGRAVITY_AGENT": "", "ANTIGRAVITY_CONVERSATION_ID": ""}),
                        mock.patch("sys.stdout", io.StringIO())]
        for p in self.patches:
            p.start()
        sync.SYNC_CACHE.unlink(missing_ok=True)
        for sid in ("s1", "s2"):
            self.grow(sid, 3)
            old = time.time() - 2 * sync.LIVE_SECONDS
            sync.os.utime(self.src / f"{sid}.jsonl", (old, old))

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def grow(self, sid, n):
        with open(self.src / f"{sid}.jsonl", "a") as f:
            for i in range(n):
                f.write(json.dumps({"type": "user", "timestamp": f"2026-11-0{1 + i % 3}T10:00:0{i % 10}Z",
                                    "message": {"role": "user", "content": f"made-up prompt {i}"}}) + "\n")

    def synced(self, *args):
        """The sessions a sync processes, and every file it leaves under the traces directory."""
        with mock.patch.object(sync, "process", wraps=sync.process) as process:
            sync.cmd_sync(list(args))
        files = {p.relative_to(sync.TRACES): p.read_bytes() for p in sorted(sync.TRACES.rglob("*")) if p.is_file()}
        return sorted(c.args[0].stem for c in process.call_args_list), files


class Incremental(SyncFixture):
    """sync (and so commit) skips a session whose state is the one recorded after its last sync, and
    a skipped session is one that syncing again would leave as it is."""

    def test_only_a_session_whose_inputs_or_outputs_changed_is_synced(self):
        self.assertEqual(self.synced()[0], ["s1", "s2"])
        names, files = self.synced()
        self.assertEqual(names, [])
        self.assertEqual(self.synced("--all"), (["s1", "s2"], files))  # skipping changed nothing
        self.grow("s1", 2)
        self.assertEqual(self.synced()[0], ["s1"])
        sync.summary_path("s2").write_text("edited by hand\n")
        self.assertEqual(self.synced()[0], ["s2"])
        sync.SESSION_NOTES.mkdir()
        sync.notes_path("s1").write_text("A made-up note.\n")
        names, files = self.synced()
        self.assertEqual(names, ["s1"])
        self.assertIn(b"A made-up note.", files[Path("s1/summary.md")])
        sync.os.utime(self.src / "s2.jsonl")  # touched: now open, so its status changes
        self.assertEqual(self.synced()[0], ["s2"])
        self.assertEqual(self.synced("s2")[0], ["s2"])  # a session named is synced whatever its state
        with mock.patch.dict(sync.os.environ, {"LLM_TRACES_FULL": "1"}):
            self.assertEqual(self.synced()[0], ["s1", "s2"])
        self.assertEqual(self.synced()[0], [])

    def test_each_workspace_keeps_a_sync_cache_of_its_own(self):
        # A shared file let a commit in one workspace empty the other's entries (VF-069).
        one, other = sync.sync_cache_path(Path("/made/up/in-the-loop")), sync.sync_cache_path(Path("/made/up/in-the-loop-ws"))
        self.assertNotEqual(one, other)
        self.assertEqual(one, sync.sync_cache_path(Path("/made/up/in-the-loop")))
        self.assertEqual((one.parent, one.name[:11], one.suffix), (sync.STATE, "sync-cache-", ".json"))

    def test_the_commit_index_is_read_again_only_after_a_session_described_a_change(self):
        real = sync.process

        def describing(*args, **kwargs):  # stands in for link_commits describing a change
            sync._describes += 1
            return real(*args, **kwargs)

        with mock.patch.object(sync, "commit_index", wraps=sync.commit_index) as index:
            self.synced()
        self.assertEqual(index.call_count, 1, "two sessions synced, nothing described: the first index serves both")
        self.grow("s1", 1)
        self.grow("s2", 1)
        with mock.patch.object(sync, "commit_index", wraps=sync.commit_index) as index, \
                mock.patch.object(sync, "process", side_effect=describing):
            sync.cmd_sync([])
        self.assertEqual(index.call_count, 3, "read once, then again after each session that described a change")

    def test_a_changed_tool_or_publish_means_syncing_again(self):
        self.synced()
        with mock.patch.object(sync, "repo_web_url", return_value="https://example.com/x/y"):
            self.assertEqual(self.synced()[0], ["s1", "s2"])
        with mock.patch.object(sync, "process", wraps=sync.process) as process:
            sync.cmd_sync([], publishing=True)
        self.assertEqual(process.call_count, 2)
        self.assertEqual(self.synced()[0], ["s1", "s2"])  # what a publish wrote is not taken as a sync's

    def test_the_commits_that_count_are_those_a_sync_would_stamp_or_list(self):
        self.synced()
        t, path = sync.datetime.fromisoformat("2026-11-02T10:00:00+00:00").timestamp(), self.src / "s1.jsonl"
        c = lambda cid, desc, author=t, immutable=False, commit="a" * 40, at=False: {
            "change_id": cid, "commit_id": commit, "immutable": immutable, "empty": False, "at": at,
            "author": author, "description": desc}
        index = [c("k1", "Done\n\nLLM-Trace: s1 sha256:" + "0" * 64, author=0), c("k2", "In the span"),
                 c("k3", "Long after", author=t + 3 * 86400), c("k4", "Old, pushed", immutable=True, commit="b" * 40),
                 c("k5", "@", author=t + 3 * 86400, at=True)]
        state = lambda index, current=False: sync.session_state(path, "ended", current, index)
        base = state(index)
        self.assertEqual([x[0] for x in base["commits"]], ["k1", "k2"])
        self.assertEqual([x[0] for x in state(index, current=True)["commits"]], ["k1", "k2", "k5"])
        for i, change in ((0, {"description": "Done"}), (0, {"immutable": True}), (1, {"description": "Edited"}),
                          (1, {"empty": True}), (1, {"author": t + 3 * 86400})):
            self.assertNotEqual(state([{**x, **change} if j == i else x for j, x in enumerate(index)]), base, (i, change))
        for i, change in ((0, {"commit_id": "c" * 40}), (2, {"description": "Edited"}), (3, {"description": "x"}),
                          (4, {"description": "y"})):
            self.assertEqual(state([{**x, **change} if j == i else x for j, x in enumerate(index)]), base, (i, change))

    @cost("tool")
    def test_described_empty_changes_keep_their_links_and_repeat_sync_can_skip_them(self):
        # Give this comparison real mutable rows regardless of the history of the checkout running it.
        self.enterContext(mock.patch.dict(os.environ, {"JJ_CONFIG": os.devnull, "JJ_USER": "Fixture",
                                                       "JJ_EMAIL": "fixture@example.invalid"}))
        sync.REPO.mkdir()

        def jj(*args):
            result = subprocess.run(["jj", *args], cwd=sync.REPO, capture_output=True, text=True)
            result.check_returncode()
            return result.stdout.strip()

        jj("git", "init", "--colocate", ".")
        (sync.REPO / ".git/info/exclude").write_text("/traces/\n")
        jj("describe", "-m", "Decision")
        jj("new")
        (sync.REPO / "a").write_text("work")
        jj("new")
        blank, work, decision = jj("log", "--no-graph", "-r", "ancestors(@, 3)", "-T", 'change_id ++ "\\n"').splitlines()
        # Only s1 produced the decision. The empty working copy must stay unlinked,
        # even with producer evidence. The unrelated nonempty change stays undescribed.
        with mock.patch.object(sync, "commits_made_by", side_effect=lambda sid: {decision, blank} if sid == "s1" else set()):
            self.synced()
        self.assertEqual([r["change_id"] for r in sync.load_manifest("s1")["commits"]], [decision])
        self.assertEqual(sync.load_manifest("s2")["commits"], [])
        operation = jj("op", "log", "--ignore-working-copy", "-n", "1", "--no-graph", "-T", "id")
        real = sync.jj

        def fixed(*args):
            return real("--at-operation", operation, *args)

        old = sync.INDEX_TEMPLATE.replace("if(description, false, empty)", "empty")
        with mock.patch.object(sync, "jj", fixed):
            with mock.patch.object(sync, "INDEX_TEMPLATE", old):
                previous = sync.commit_index()
                processed, files = self.synced("--all")
                self.assertEqual(processed, ["s1", "s2"])
                self.assertEqual(self.synced(), ([], files))
            now = sync.commit_index()
            self.assertEqual({r["change_id"] for r in previous if r["empty"]}, {decision, blank})
            self.assertEqual({r["change_id"] for r in now if r["empty"]}, {blank})
            self.assertEqual({r["change_id"] for r in now}, {decision, work, blank})
            self.assertEqual(now, [dict(r, empty=False) if r["description"] else r for r in previous])
            # Re-evaluate the one affected cache entry. Rendered output, including
            # both manifests, must agree on a retry and on a fresh sync.
            self.assertEqual(self.synced(), (["s1"], files))
            self.assertEqual(self.synced(), ([], files))
            self.assertEqual(self.synced("--all"), (["s1", "s2"], files))

    @contextlib.contextmanager
    def _fixed_history(self):
        # A parent workspace can commit between the index and its reference queries.
        operation = sync.jj("op", "log", "--ignore-working-copy", "-n", "1", "--no-graph", "-T", "id")
        operation.check_returncode()
        jj = sync.jj

        def pinned(*args):
            return jj("--at-operation", operation.stdout.strip(), "--ignore-working-copy", *args)

        with mock.patch.object(sync, "jj", pinned):
            yield

    def _reference_changes(self, spans):
        """Ask jj itself for both sets. Restrict both to this line, including the trailer search."""
        wanted = {sid: set() for sid in spans}
        # The previous description(substring:...) also matched a session ID
        # that was a prefix of another ID, anywhere in the commit message.
        marker = "LLM-Trace: "
        lengths = {len(sid) for sid in spans}
        for row in sync.jj_commits(f'::@ & description(substring:"{marker}")', must=True):
            text = row["description"]
            for match in re.finditer(marker, text):
                for n in lengths:
                    sid = text[match.end():match.end() + n]
                    if sid in wanted:
                        wanted[sid].add(row["change_id"])

        # Use jj's timestamp predicates independently of the cached index.
        # One bit per session on each change. Bound the template below the OS argument limit.
        made = 'mutable() & ::@ & ~(empty() & description(exact:""))'
        sids = sorted(spans)
        for i in range(0, len(sids), 300):
            part = sids[i:i + 300]
            marks = " ++ ".join(f'if(author.timestamp().after("{spans[sid]["started"]}") && '
                                f'author.timestamp().before("{spans[sid]["ended"]}"), "1", "0")' for sid in part)
            listed = sync.jj("log", "--no-graph", "-r", made, "-T", f'change_id ++ " " ++ {marks} ++ "\\n"')
            self.assertEqual(listed.returncode, 0, listed.stderr[:300])
            for line in listed.stdout.splitlines():
                change, bits = line.split()
                self.assertEqual(len(bits), len(part))
                self.assertFalse(set(bits) - {"0", "1"})
                for sid, bit in zip(part, bits):
                    if bit == "1":
                        wanted[sid].add(change)
        return wanted

    def test_the_span_covers_what_jj_counts_as_made(self):
        self.enterContext(mock.patch.dict(promotion._PUBLISHED))  # leave no answer about this repository to other tests
        with mock.patch.object(sync, "REPO", Path(sync.__file__).resolve().parents[2]), \
                mock.patch.object(sync, "TRACES", Path(sync.__file__).resolve().parents[1] / "traces"):
            if not sync.has_jj():
                self.skipTest("no jj")
            with self._fixed_history():
                index = sync.commit_index()
                spans = {sid: m for sid, m in sync.all_manifests().items() if m.get("started") and m.get("ended")}
                wanted = self._reference_changes(spans)
                self.assertTrue(any(wanted.values()), "no session with a change to compare")
                for sid in spans:
                    state = sync.session_state(self.src / f"{sid}.jsonl", "ended", False, index)
                    self.assertLessEqual(wanted[sid], {x[0] for x in state["commits"]}, sid)

    @cost("tool")
    def test_batched_span_queries_match_the_original_revsets_across_a_batch_boundary(self):
        self.enterContext(mock.patch.dict(os.environ, {"JJ_CONFIG": os.devnull, "JJ_USER": "Fixture",
                                                       "JJ_EMAIL": "fixture@example.invalid"}))
        sync.REPO.mkdir()

        def stamp(second):
            return f"2026-11-01T10:00:0{second}Z"

        def jj(second, *args):
            env = dict(os.environ, JJ_TIMESTAMP=stamp(second))
            return subprocess.run(["jj", *args], cwd=sync.REPO, env=env, check=True,
                                  capture_output=True, text=True).stdout.strip()

        jj(0, "git", "init", "--colocate", ".")
        jj(0, "describe", "-m", sync.set_trailer("Earlier", "s300", "a" * 64))
        jj(1, "new", "-m", "Described empty")
        jj(2, "new")
        (sync.REPO / "work").write_text("undescribed but nonempty")
        jj(2, "status")  # snapshot the file before the next change gets its timestamp
        jj(3, "new", "-m", "Exact end")
        jj(4, "new")  # undescribed and empty
        jj(2, "new", "--no-edit", "-r", "@--", "-m", sync.set_trailer("Sibling", "s299", "b" * 64))
        blank, end, work, start, earlier = jj(4, "log", "--no-graph", "-r", "ancestors(@, 5)",
                                              "-T", 'change_id ++ "\\n"').splitlines()
        spans = {f"s{i:03}": dict(started=stamp(1 if i % 2 else 2), ended=stamp(3 if i % 2 else 5))
                 for i in range(302)}
        spans["s30"] = spans["s300"]  # the old substring query matches s300 too
        with self._fixed_history():
            with mock.patch.object(sync, "jj", wraps=sync.jj) as commands:
                wanted = self._reference_changes(spans)
                self.assertEqual(commands.call_count, 3)
            # Keep the original individual queries as an independent reference
            # for both time windows, the sibling and both sides of the split.
            for sid in ("s000", "s001", "s299", "s30", "s300", "s301"):
                m = spans[sid]
                made = (f'mutable() & ::@ & author_date(after:"{m["started"]}") & author_date(before:"{m["ended"]}")'
                        f' & ~(empty() & description(exact:""))')
                dates = {x["change_id"] for x in sync.jj_commits(made, must=True)}
                tagged = f'::@ & description(substring:"LLM-Trace: {sid}")'
                trailers = {x["change_id"] for x in sync.jj_commits(tagged, must=True)}
                self.assertEqual(dates, {start, work} if m["started"] == stamp(1) else {work, end})
                self.assertNotIn(blank, dates)
                self.assertEqual(trailers, {earlier} if sid in ("s30", "s300") else set())
                self.assertEqual(wanted[sid], dates | trailers, sid)
            for sid, span in spans.items():
                expected = {start, work} if span["started"] == stamp(1) else {work, end}
                if sid in ("s30", "s300"):
                    expected.add(earlier)
                self.assertEqual(wanted[sid], expected, sid)


class RunningSession(SyncFixture):
    """A commit includes the session that makes it, wherever its client keeps the transcript."""

    def test_the_running_session_is_synced_from_another_workspaces_folder_and_no_other_session_is_touched(self):
        self.synced()  # the checkout's own two, rendered
        home = Path(self.tmp.name) / "home"
        elsewhere = home / ".claude" / "projects" / "-made-up-other-workspace"
        elsewhere.mkdir(parents=True)
        src, self.src = self.src, elsewhere
        self.grow("s9", 2)  # a session started in another workspace, which now commits from this one
        self.src = src
        as_it_was = {p: p.read_bytes() for p in sorted(sync.TRACES.rglob("*")) if p.is_file()}
        with mock.patch.dict(sync.os.environ, {"HOME": str(home), "CODEX_HOME": str(home / ".codex"), "CLAUDE_CODE_SESSION_ID": "s9"}), \
                mock.patch.object(sync, "process", wraps=sync.process) as process:
            sync.cmd_sync([], render=False)  # as `sync.py commit` syncs
            self.assertEqual([c.args[0] for c in process.call_args_list], [elsewhere / "s9.jsonl"])
            self.assertTrue(process.call_args.kwargs["current"], "the running session: @ is its working copy")
            self.assertEqual(sync.load_manifest("s9")["stats"]["turns"], 2)
            for path, data in as_it_was.items():  # no other session's manifest, summary or metrics was written again
                self.assertEqual(path.read_bytes(), data, path)
            process.reset_mock()
            sync.cmd_sync([], render=False)
            self.assertEqual(process.call_args_list, [], "unchanged since: not synced again")
        with mock.patch.dict(sync.os.environ, {"HOME": str(home), "CODEX_HOME": str(home / ".codex"), "CLAUDE_CODE_SESSION_ID": "s1"}):
            self.assertIsNone(sync.running_transcript("s1", sync.session_transcripts()), "one of the checkout's own: once")
            self.assertIsNone(sync.running_transcript("no-such-session", []), "no transcript on this machine")
            self.assertIsNone(sync.running_transcript(None, []))


class PolicyVersion(SyncFixture):
    """A manifest records the rules' version its log was made under, and a bump that changes no log rewrites none."""

    def test_a_bump_of_the_redaction_policy_rewrites_only_the_manifest_of_a_log_it_changed(self):
        self.synced()
        as_it_was = {sid: sync.manifest_path(sid).read_bytes() for sid in ("s1", "s2")}
        made_under = sync.load_manifest("s1")["redaction_policy"]
        with mock.patch.object(sync, "REDACTION_POLICY", made_under + 1):
            processed, _ = self.synced("--all")  # as the first commit after the bump syncs every session
            self.assertEqual(processed, ["s1", "s2"])
            self.assertEqual({sid: sync.manifest_path(sid).read_bytes() for sid in ("s1", "s2")}, as_it_was)
            self.grow("s1", 1)  # a log made under the new rules says so
            self.synced()
            self.assertEqual((sync.load_manifest("s1")["redaction_policy"], sync.load_manifest("s2")["redaction_policy"]),
                             (made_under + 1, made_under))


class Rendering(SyncFixture):
    """An ordinary commit's sync writes a session's manifest and leaves what is generated from it for the next
    rendering; `check` compares the generated files only when it is asked to."""

    def test_a_commits_sync_writes_the_manifest_alone_and_the_next_rendering_catches_up(self):
        _, first = self.synced()  # the sessions' first sync: everything is made, so that links resolve
        self.assertTrue(all(Path(sid) / name in first for sid in ("s1", "s2") for name in ("manifest.json", "summary.md", "metrics.json")))
        self.grow("s1", 2)
        with mock.patch.object(sync, "process", wraps=sync.process) as process:
            sync.cmd_sync([], render=False)  # as `sync.py commit` calls it
        self.assertEqual([c.args[0].stem for c in process.call_args_list], ["s1"])
        sync.write_index.assert_called_once()  # by the first sync alone
        after = {p.relative_to(sync.TRACES): p.read_bytes() for p in sorted(sync.TRACES.rglob("*")) if p.is_file()}
        changed = sorted(str(p) for p in after if after[p] != first.get(p))
        self.assertEqual([c for c in changed if "logs" not in c], ["s1/manifest.json"])
        self.assertEqual(json.loads(after[Path("s1/manifest.json")])["stats"]["turns"], 5)
        # Nothing changed since, and the session is still owed its rendering: a sync by hand gives it, once.
        synced, rendered = self.synced()
        self.assertEqual(synced, ["s1"])
        self.assertNotEqual(rendered[Path("s1/summary.md")], after[Path("s1/summary.md")])
        self.assertNotEqual(rendered[Path("s1/metrics.json")], after[Path("s1/metrics.json")])
        self.assertIn(b"made-up prompt 1", rendered[Path("s1/summary.md")])
        self.assertEqual(self.synced()[0], [])
        self.assertEqual(sync.write_index.call_count, 3)  # by each sync that renders, never by the commit's

    def test_check_compares_generated_files_only_when_asked(self):
        self.synced()
        self.grow("s1", 2)
        sync.cmd_sync([], render=False)
        manifests, redact = sync.all_manifests(), MadeUpRedactor()
        behind = "s1: metrics.json does not match the log and manifest (run sync)"
        self.assertIn(behind, sync.check_sessions(manifests, redact, False)[0])                      # as a promotion asks
        self.assertEqual(sync.check_sessions(manifests, redact, False, rendered=False)[0], [])       # as a commit asks
        with mock.patch.object(sync, "render_traces_readme", return_value="another overview"), \
                mock.patch.object(sync, "INDEX", sync.TRACES / "no-index.json"), \
                mock.patch.object(sync, "metrics_files", return_value=[]), mock.patch.object(sync, "render_rollup", return_value="x"), \
                mock.patch.object(sync, "render_loops", return_value=("x", "y")), mock.patch.object(sync, "DECISIONS", sync.REPO / "decisions"):
            self.assertEqual(sync.check_global_files(manifests, redact, rendered=False), [])
            self.assertIn("llm-dlc/traces/README.md does not match the manifests (run sync)", sync.check_global_files(manifests, redact))


class Trailers(unittest.TestCase):
    """A commit is stamped with its session and log, and nothing that is only true after a promotion."""
    SID, OTHER = "11111111-2222-4333-8444-555555555555", "99999999-2222-4333-8444-555555555555"

    def test_a_new_commit_carries_the_identifier_alone_and_older_links_are_taken_out_with_their_trailer(self):
        with mock.patch.object(sync, "repo_web_url", return_value="https://forge.example/owner/repo"):
            stamped = sync.set_trailer("Made-up summary\n\nMade-up body.", self.SID, "a" * 64)
            self.assertEqual(stamped, f"Made-up summary\n\nMade-up body.\n\nLLM-Trace: {self.SID} sha256:{'a' * 64}\n")
            self.assertEqual(sync.session_trailers(stamped), [(self.SID, "a" * 64)])
            # A change stamped the older way and stamped again (the working copy is, at every sync): its two links
            # go with the old identifier, and another session's lines and other trailers stay as they are.
            old = ("Made-up summary\n\nCo-Authored-By: Someone <someone@example.com>\n"
                   f"LLM-Trace-Summary: https://forge.example/owner/repo/blob/main/llm-dlc/traces/{self.SID}/summary.md\n"
                   f"LLM-Trace-Log: https://terminalvalue.net/raw-traces/{self.SID}/{'a' * 64}.jsonl.gz\n"
                   f"LLM-Trace: {self.SID} sha256:{'a' * 64}\n"
                   f"LLM-Trace-Summary: https://forge.example/owner/repo/blob/main/llm-dlc/traces/{self.OTHER}/summary.md\n"
                   f"LLM-Trace: {self.OTHER} sha256:{'c' * 64}\n")
            again = sync.set_trailer(old, self.SID, "b" * 64)
        self.assertEqual(again.count(self.SID), 1)
        self.assertIn(f"LLM-Trace: {self.SID} sha256:{'b' * 64}\n", again)
        self.assertIn(f"/traces/{self.OTHER}/summary.md\nLLM-Trace: {self.OTHER} sha256:{'c' * 64}\n", again)
        self.assertIn("Co-Authored-By: Someone", again)
        self.assertEqual(sorted(sync.session_trailers(again)), sorted([(self.SID, "b" * 64), (self.OTHER, "c" * 64)]))
        self.assertEqual(sync.commit_summary(again), "Made-up summary")

    def test_trace_says_what_a_commits_trailer_resolves_to(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            row = "\t".join(["k" * 32, "c" * 40, "false", json.dumps(f"Made-up summary\n\nLLM-Trace: {self.SID} sha256:{'a' * 64}\n"
                                                                       f"LLM-Trace: {self.OTHER} sha256:{'b' * 64}\n")])
            manifest = {"title": "A made-up session", "logs": {"a" * 64: {"url": None}}}
            with mock.patch.object(sync, "REPO", root), mock.patch.object(sync, "TRACES", root / "llm-dlc" / "traces"), \
                    mock.patch.object(sync, "jj", return_value=sync.subprocess.CompletedProcess([], 0, row + "\n", "")), \
                    mock.patch.object(sync, "workspace_roots", return_value=[]), mock.patch("sys.stdout", io.StringIO()) as out:
                sync.manifest_path(self.SID).parent.mkdir(parents=True)
                sync.manifest_path(self.SID).write_text(json.dumps(manifest))
                self.assertEqual(sync.cmd_trace(["made-up-rev"]), 0)
                pending = out.getvalue()
                sync.log_path(self.SID, "a" * 64).parent.mkdir(parents=True)
                sync.log_path(self.SID, "a" * 64).write_bytes(b"x")
                sync.cmd_trace([])
                stored = out.getvalue()[len(pending):]
                manifest["logs"]["a" * 64]["url"] = "https://cdn.example/a.jsonl.gz"
                sync.manifest_path(self.SID).write_text(json.dumps(manifest))
                sync.cmd_trace([])
                public = out.getvalue()[len(pending) + len(stored):]
        self.assertIn("A made-up session", pending)
        self.assertIn(f"log      {'a' * 12}  pending, and stored in no workspace of this machine", pending)
        self.assertIn(f"session {self.OTHER}  (no manifest of it in this checkout", pending)
        self.assertIn("pending: stored in this workspace; a promotion uploads it", stored)
        self.assertIn("public  https://cdn.example/a.jsonl.gz", public)


class CommitChecks(unittest.TestCase):
    """commit runs the check after it has committed, with the redactor its sync used, so agents need
    no separate `check`; its notes are counted rather than listed."""

    def test_commit_checks_what_it_committed_and_fails_on_an_error(self):
        for found, expected in ((0, 0), (1, 1)):
            calls, redact = [], object()
            ok = lambda *a, **k: sync.subprocess.CompletedProcess(a, 0, "", "")
            with mock.patch.object(sync, "jj", side_effect=lambda *a: calls.append(("jj",) + a[:1]) or ok()), \
                 mock.patch.object(sync, "jj_commits", return_value=[{"change_id": "k" * 32}]), \
                 mock.patch.object(sync, "cmd_sync", side_effect=lambda a, **k: calls.append(("sync", k)) or redact), \
                 mock.patch.object(sync, "cmd_check", side_effect=lambda a, **k: calls.append(("check", k)) or found), \
                 mock.patch("sys.stdout", io.StringIO()), mock.patch("sys.stderr", io.StringIO()) as err:
                self.assertEqual(sync.cmd_commit(["-m", "Made-up summary", "-m", "Made-up body"]), expected)
            # the diff is the look at whether the commit changed the verification queue (nudge_queue)
            # the sync writes manifests alone (render off): the generated files wait for a promotion
            self.assertEqual(calls, [("jj", "describe"), ("sync", {"render": False}), ("jj", "new"), ("jj", "diff"),
                                     ("check", {"redact": redact, "notes_listed": False})])
            self.assertEqual("found errors" in err.getvalue(), bool(found))

    def test_query_hashes_replay_in_plain_escaped_and_nested_urls(self):
        from urllib.parse import quote
        rules = redaction_rules.Rules([], "")
        digest = hashlib.sha256(b"made up").digest()
        marker = redaction_rules.QUERY_HASH_MARKER
        url = "https://mirror.invalid/download"
        b64 = base64.b64encode(digest).decode()
        for value in (digest.hex(), digest.hex().upper(), digest.hex()[:8], "deadbeef",
                      b64, quote(b64, safe=""), base64.urlsafe_b64encode(digest).decode().rstrip("="),
                      "sha256:" + digest.hex(), "sha256-" + b64, marker + digest.hex()):
            for sep in ("&", "&amp;", r"\u0026"):
                raw = url + "?page=2" + sep + "foo=" + value + sep + "foo=" + value + "#top"
                expected = raw.replace(value, marker)
                with self.subTest(value=value, separator=sep):
                    self.assertEqual(rules.string(raw), expected)
                    self.assertEqual(rules.string(expected), expected)
                    log = json.dumps({"text": raw}).encode()
                    self.assertTrue(redaction_rules.query_hashes_in_log(log))
                    self.assertFalse(redaction_rules.query_hashes_in_log(rules(log.decode())))
        nested = quote(url + "?tag=" + digest.hex() + "&lang=en#section", safe="")
        raw = url + "?next=" + nested + "&other=" + digest.hex()
        self.assertEqual(rules.string(raw), raw.replace(digest.hex(), marker))
        for nested in (url + "?next=" + url + "?tag=", url.replace("/", r"\/") + "?tag="):
            self.assertEqual(rules.string(nested + digest.hex()), nested + marker)
        redirects = (url + "?next=") * 12
        self.assertEqual(rules.string(redirects + "ordinary"), redirects + "ordinary")
        self.assertEqual(rules.string(redirects + digest.hex()), redirects + marker)
        for value in (digest.hex()[:7], "12345678", "20261208", "open", "", "%GG", "xyz" + digest.hex()):
            raw = url + "?q=" + value
            self.assertEqual(rules.string(raw), raw)
        for raw in (digest.hex(), url + "/" + digest.hex(), url + "#?q=" + digest.hex(), "q=" + digest.hex()):
            self.assertEqual(rules.string(raw), raw)
        for suffix in ("]", ").", "\u00a0", "\x1b[0m"):
            self.assertEqual(rules.string(url + "?q=" + digest.hex() + suffix), url + "?q=" + marker + suffix)
        two = url + "?tag=" + digest.hex() + " and " + url + "?ref=" + digest.hex()[:7]
        self.assertEqual(rules.string(two), two.replace(digest.hex(), marker))
        self.assertIn("[REDACTED:signed-url]", rules.string(url + "?sig=" + digest.hex()))

    def test_the_credentials_of_a_signed_url_are_redacted_and_refused_at_a_checkpoint(self):
        # VF-088, with made-up values: the parameter's name stays, its value goes, in every way a URL is written.
        r = sync.Redactor()
        value = "madeup" + "0123456789abcdef"
        for written in (f"https://b.s3.example.invalid/x.jar?X-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Credential={value}%2F20261129&X-Amz-Signature={value}",
                        f'{{"to": "https://b.example.invalid/x?X-Goog-Signature={value}\\u0026sig={value}"}}',
                        f"https://acct.blob.example.invalid/c/f?sv=2020&sig={value}%3D", f"next=%3FX-Amz-Security-Token%3D{value}",
                        f"https://cdn.example.invalid/f?Key-Pair-Id={value}&amp;Signature={value}"):
            self.assertNotIn(value, r.string(written), written)
            self.assertIn("[REDACTED:signed-url]", r.string(written))
            self.assertIn("signed-url", r.leak_hits(written), written)
            self.assertNotIn("signed-url", r.leak_hits(r.string(written)))
        clean = r.string("https://example.invalid/?sig=" + value)
        self.assertIn("signed-url", r.leak_hits(clean + value))
        self.assertIn("signed-url", r.leak_hits(clean + "&sig=" + value))
        marker = "[REDACTED:env-secret]"
        for prefix in ("?X-Amz-Security-Token=", "&X-Amz-Credential=", r"\u0026X-Goog-Signature=",
                       "&amp;Signature=", "%3FX-Amz-Signature%3D", "%26Key-Pair-Id%3D", "?sig="):
            for end in ("", "&next=1", " ", "\n", '"', "'", "\\", "#fragment", "<", ">"):
                with self.subTest(prefix=prefix, end=end):
                    marked = prefix + marker + end
                    self.assertEqual(r.string(marked), marked)
                    self.assertNotIn("signed-url", r.leak_hits(marked))
                    extra = prefix + marker + value + end
                    self.assertEqual(r.string(extra), prefix + "[REDACTED:signed-url]" + end)
                    self.assertIn("signed-url", r.leak_hits(extra))
        for malformed in ("[redacted:env-secret]", "[REDACTED:]", "[REDACTED:env-secret", "[REDACTED:env--secret]"):
            self.assertIn("signed-url", r.leak_hits("?sig=" + malformed))
        self.assertIn("X-Amz-Algorithm=AWS4-HMAC-SHA256", r.string(f"https://b.example.invalid/x?X-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Signature={value}"))
        for plain in ("https://repo.spring.io/milestone/org/x/1/x-1.jar", "the Signature=short", "?policy=a", "a signature of 0123456789abcdef"):
            self.assertEqual(r.string(plain), plain)
        # Code and data that use the same words, outside a URL's query: left alone.
        for code in ("Signature signature = Signature.getInstance(\"SHA256withRSA\");", "byte[] sig = signer.sign(payloadBytes);",
                     "if (flags && sig == expectedSignature) { return policy; }", "String Policy = \"RetryPolicySettings\";",
                     '{"Signature": "SHA256withRSAandMGF1", "Policy": "AllowAllConnections", "sig": "ed25519-example"}',
                     "sig=0123456789abcdef in a shell", "SIGNATURE=madeupvalue0123 ./run.sh", "x &Signature=" ):
            self.assertEqual(r.string(code), code, code)
            self.assertNotIn("signed-url", r.leak_hits(code), code)
        import checkpoint
        self.assertIn("signed-url", checkpoint.STRICT_KINDS)

    def test_a_source_fetched_outside_the_list_is_read_for_check_from_the_machines_receipts(self):
        # check warns for each (jobs/pipeline.py proposed_sources); this is the reading it rests on, which failed silently once
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "receipts").mkdir()
            (Path(d) / "receipts" / "k.json").write_text(json.dumps({"key": "k" * 64, "at": "2026-11-29T15:00:00+00:00", "fetch": {
                "unlisted": [{"folder": "https://maven.example.invalid/repository/", "first": "https://maven.example.invalid/repository/a.pom", "requests": 4}]}}))
            with mock.patch.dict(os.environ, {"VERIFY_READINESS_DIR": d}):
                rows = [r for r in sync.proposed_sources() if r["folder"] == "https://maven.example.invalid/repository/"]
        self.assertEqual([(r["requests"], r["resolutions"]) for r in rows], [(4, ["k" * 12])])

    def test_notes_are_counted_when_not_listed(self):
        layout = sync.verification_layout()
        layout.REVIEWED_HEAVY_RECEIPTS = {}  # the repository's reviewed receipts would add a note of their own

        def report(listed):
            with mock.patch.object(sync, "reviewed_problems", return_value=[]), \
                 mock.patch.object(sync, "allowlist_problems", return_value=([], [])), \
                 mock.patch.object(sync, "decision_problems", return_value=[]), \
                 mock.patch.object(sync, "all_manifests", return_value={}), \
                 mock.patch.object(sync, "check_sessions", return_value=([], ["made-up warning"], ["n1", "n2"], 0)), \
                 mock.patch.object(sync, "check_trailers", return_value=([], [])), \
                 mock.patch.object(sync, "check_global_files", return_value=[]), \
                 mock.patch.object(sync, "run_notes", return_value=[]), \
                 mock.patch.object(sync, "verification_layout", return_value=layout), \
                 mock.patch.object(sync, "proposed_sources", return_value=[]), \
                 mock.patch.object(sync.redaction_rules, "source_hash", return_value=sync.redaction_rules.RULES_HASH), \
                 mock.patch.object(sync, "Redactor", MadeUpRedactor), mock.patch("sys.stdout", io.StringIO()) as out:
                self.assertEqual(sync.cmd_check([], notes_listed=listed), 0)
            return out.getvalue()
        listed, counted = report(True), report(False)
        self.assertIn("note  n1", listed)
        self.assertNotIn("note ", counted)
        self.assertIn("warn  made-up warning", counted)
        self.assertIn("3 note(s) needing no action (sync.py check lists them)", counted)  # n1, n2, and what is not compared
        self.assertIn("rendered at a promotion", listed)


class PublicationGate(unittest.TestCase):
    @cost("tool")
    def test_push_usage_precedes_every_external_effect(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.chdir(folder):
            subprocess.run(["git", "init", "-q"], check=True)
            self.assertEqual(subprocess.check_output(["git", "status", "--porcelain"]), b"")
            calls = []
            svc = mock.Mock()
            svc.repo.uncommitted_work.return_value = []
            svc.operations.without_skip_tests.side_effect = sync.without_skip_tests
            svc.operations.tests_gate.side_effect = lambda _: calls.append("tests") or True
            svc.state.journaled.side_effect = lambda *a, **kw: calls.append("journal") or contextlib.nullcontext("step")
            def remote(args, step):
                calls.extend(["upload", ("remote", args)])
                return 0
            svc.traces.publish.side_effect = remote
            flags = ["--bookmark", "main", "--remote", "stand-in"]
            with mock.patch.object(sync, "services", return_value=svc), mock.patch.object(sync, "Operation", return_value=contextlib.nullcontext()) as lock, \
                    mock.patch.object(sync, "save_perf"), mock.patch.object(sync, "rehearsal_problem", return_value=None), \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(sync.main(["push", "--help"]), 0)
                self.assertEqual(sync.main(["push", "--unsupported-push-option"]), 2)
                self.assertEqual(calls, [])
                lock.assert_not_called()
                self.assertEqual(sync.main(["push", *flags]), 0)
                self.assertEqual(calls, ["tests", "journal", "upload", ("remote", flags)])

    """push's last step before `jj git push`: the revision it publishes holds, byte for byte, the
    trace files that `check` read on disk, and every log its new commits point at is uploaded."""

    SID = "made-up-session"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = root = Path(self.tmp.name)
        llm = root / "llm-dlc"
        self.patches = [mock.patch.object(sync, name, value) for name, value in (
            ("REPO", root), ("TRACES", llm / "traces"), ("SESSION_NOTES", llm / "session-notes"),
            ("INDEX", llm / "index.json"), ("TRACES_README", llm / "traces" / "README.md"),
            ("METRICS_ROLLUP", llm / "traces" / "metrics.json"), ("REVIEWED", llm / "reviewed.json"),
            ("ALLOWLIST", llm / "allowlist.json"))]
        for p in self.patches:
            p.start()
        self.git("init", "-q")
        self.sha = "ab" * 32
        self.write_session(url=True)
        for path, text in ((sync.INDEX, "{}\n"), (sync.TRACES_README, "# made-up\n"), (sync.METRICS_ROLLUP, "{}\n"),
                           (llm / "unrelated.md", "not a trace file\n")):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def git(self, *args: str) -> str:
        env = {**sync.os.environ, "GIT_AUTHOR_NAME": "Made Up", "GIT_AUTHOR_EMAIL": "made-up@example.com",
               "GIT_COMMITTER_NAME": "Made Up", "GIT_COMMITTER_EMAIL": "made-up@example.com"}
        return sync.subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True,
                                   text=True, env=env).stdout.strip()

    def write_session(self, url: bool, withdrawn: bool = False):
        info = {"url": sync.log_url(self.SID, self.sha)} if url else {}
        if withdrawn:
            info = {"withdrawn": "made-up reason"}
        d = sync.session_dir(self.SID)
        d.mkdir(parents=True, exist_ok=True)
        sync.manifest_path(self.SID).write_text(json.dumps({"schema": sync.SCHEMA, "log": {"sha256": self.sha},
                                                            "logs": {self.sha: info}}) + "\n")
        sync.summary_path(self.SID).write_text("# made-up summary\n")
        sync.metrics_path(self.SID).write_text("{}\n")

    def snapshot(self) -> str:
        """A commit of the working files, made with plumbing (no `git commit` in this repo)."""
        self.git("add", "-A")
        return self.git("commit-tree", "-m", "made-up", self.git("write-tree"))

    def gate(self, commit: str, pushed_desc: str | None = None) -> list[str]:
        desc = pushed_desc if pushed_desc is not None else f"Made-up change\n\n{sync.TRAILER}: {self.SID} sha256:{self.sha}\n"
        listed = sync.subprocess.CompletedProcess([], 0, commit + "\n", "")
        with mock.patch.object(sync, "jj", return_value=listed) as jj, \
             mock.patch.object(sync, "jj_commits", return_value=[{"change_id": "k" * 32, "description": desc}]) as pushed:
            errors = sync.publication_gate("bookmarks(exact:\"main\")")
        self.assertEqual(jj.call_args.args[:4], ("log", "--no-graph", "-r", "bookmarks(exact:\"main\")"))
        self.assertEqual(pushed.call_args.args, (f"::(bookmarks(exact:\"main\")) ~ {sync.LOGS_PUBLISHED}",))
        return errors

    @cost("tool")
    def test_the_checked_revision_passes(self):
        self.assertEqual(self.gate(self.snapshot()), [])

    @cost("tool")
    def test_a_file_changed_since_the_commit_is_caught(self):
        commit = self.snapshot()
        sync.summary_path(self.SID).write_text("# made-up summary, edited after the commit\n")
        errors = self.gate(commit)
        self.assertEqual(len(errors), 1)
        self.assertIn("summary.md differs from the copy that was checked", errors[0])

    @cost("tool")
    def test_files_check_did_not_read_are_caught(self):
        log = sync.log_path(self.SID, self.sha)  # gitignored in the real repo; committed here by mistake
        log.parent.mkdir(parents=True)
        log.write_bytes(gzip.compress(b"made-up\n"))
        stray = sync.SESSION_NOTES / "no-such-session.md"
        stray.parent.mkdir(parents=True)
        stray.write_text("made-up note\n")
        errors = self.gate(self.snapshot())
        self.assertEqual(len(errors), 2)
        self.assertTrue(all("is in the revision but was not checked" in e for e in errors))

    @cost("tool")
    def test_a_checked_file_missing_from_the_revision_is_caught(self):
        commit = self.snapshot()
        sync.notes_path(self.SID).parent.mkdir(parents=True)
        sync.notes_path(self.SID).write_text("made-up note\n")
        errors = self.gate(commit)
        self.assertEqual(len(errors), 1)
        self.assertIn("was checked but is not in the revision", errors[0])

    @cost("tool")
    def test_a_pushed_commit_must_point_at_an_uploaded_log(self):
        self.write_session(url=False)
        errors = self.gate(self.snapshot())
        self.assertEqual(len(errors), 1)
        self.assertIn("which is not uploaded", errors[0])
        self.write_session(url=False, withdrawn=True)
        self.assertEqual(self.gate(self.snapshot()), [])
        legacy = f"Made-up change\n\n{sync.TRAILER}: {self.SID}\n"  # no sha256: nothing to fetch
        self.assertEqual(self.gate(self.snapshot(), legacy), [])

    @cost("tool")
    def test_a_revset_jj_cannot_resolve_fails(self):
        failed = sync.subprocess.CompletedProcess([], 1, "", "made-up revset error")
        with mock.patch.object(sync, "jj", return_value=failed):
            errors = sync.publication_gate("nope(")
        self.assertEqual(len(errors), 1)
        self.assertIn("made-up revset error", errors[0])

    @cost("tool")
    def test_what_a_push_publishes(self):
        self.assertEqual(sync.push_revisions(["--bookmark", "main"]), 'bookmarks(exact:"main")')
        from sync_commands import push
        for flags in (["--branch", "main", "--revisions=@-"], ["--bookmark=main", "--revision", "@-"]):
            self.assertIsNone(push.usage(flags))
            self.assertEqual(sync.push_revisions(flags), 'bookmarks(exact:"main") | (@-)')
        self.assertEqual(sync.push_revisions(["-b=glob:feat*", "--remote", "origin"]), 'bookmarks(glob:"feat*")')
        self.assertEqual(sync.push_revisions(["-b", "main", "-r", "@-", "--change=xyz"]),
                         'bookmarks(exact:"main") | (@-) | (xyz)')
        self.assertEqual(sync.push_revisions(["--all"]), "bookmarks()")
        self.assertEqual(sync.push_revisions([]), "bookmarks() ~ ::remote_bookmarks()")

    @cost("tool")
    def test_push_stops_before_git_when_the_gate_fails(self):
        for problems, pushed in ((["made-up problem"], False), ([], True)):
            ok = sync.subprocess.CompletedProcess([], 0, "", "")
            with mock.patch.object(sync, "uncommitted_work", return_value=[]), \
                 mock.patch.object(sync, "jj_commits", return_value=[{"change_id": "k" * 32, "description": "Made-up\n"}]), \
                 mock.patch.object(sync, "jj", return_value=ok), mock.patch.object(sync, "cmd_sync"), \
                 mock.patch.object(sync, "cmd_check", return_value=0), mock.patch.object(sync, "cmd_upload", return_value=0), \
                 mock.patch.object(sync, "write_index"), mock.patch.object(sync, "all_manifests", return_value={}), \
                 mock.patch.object(sync, "publication_gate", return_value=problems) as gate, \
                 mock.patch.object(sync.subprocess, "run", return_value=ok) as run, \
                 mock.patch("sys.stdout", io.StringIO()), mock.patch("sys.stderr", io.StringIO()):
                self.assertEqual(sync.cmd_push(["--bookmark", "main"]), 0 if pushed else 1)
            gate.assert_called_once_with('bookmarks(exact:"main")')
            self.assertEqual(run.called, pushed)


class HookCursor(unittest.TestCase):
    """The Stop hook reads a transcript from its cursor and sends what reading it whole sends."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.state_new, self.state_old = root / "state-new", root / "state-old"
        self.sent = []
        self.down = False

        def urlopen(req, timeout=None):
            if self.down:
                raise OSError("down")
            self.sent.append(json.loads(gzip.decompress(req.data)))
            return mock.MagicMock()
        self.patches = [mock.patch.object(sync, "REPO", root), mock.patch.object(sync, "TRACES", root / "traces"),
                        mock.patch.object(sync, "langfuse_config", return_value=("http://stub.invalid", "pk", "sk")),
                        mock.patch.object(sync.urllib.request, "urlopen", side_effect=urlopen)]
        for p in self.patches:
            p.start()
        sync.TRANSCRIPT_CACHE.unlink(missing_ok=True)
        sync.save_manifest("s1", {"session_id": "s1", "log": {"sha256": "0" * 64}})
        self.transcript = root / "project" / "s1.jsonl"
        self.transcript.parent.mkdir()
        self.transcript.write_bytes(b"")
        self.r = MadeUpRedactor()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def reference(self):
        """The hook as it was: redact and parse the whole transcript."""
        entries = sync.read_jsonl(self.r(self.transcript.read_text(errors="replace")))
        m = {**sync.load_manifest("s1"), **sync.summarize(entries, self.r.string(str(sync.REPO)))}
        return sync.export_langfuse("s1", entries, m, live=False)

    def both(self):
        """What the reference and the hook send, each with its own state."""
        out = []
        for state, run in ((self.state_old, self.reference), (self.state_new, lambda: sync.hook_export(self.transcript, self.r))):
            with mock.patch.object(sync, "STATE", state):
                try:
                    run()
                except OSError:
                    pass
            out.append(self.sent[:])
            self.sent.clear()
        return out

    @staticmethod
    def turn(rng, n):
        ts = lambda k: "2026-11-03T10:%02d:%02dZ" % (n % 60, k)
        text = lambda: random_text(rng)
        lines = [{"type": "user", "uuid": f"p{n}-{rng.random()}", "timestamp": ts(0), "message": {"role": "user", "content": text()}}]
        for k in range(rng.randint(0, 3)):
            tid = f"t{n}.{k}"
            lines.append({"type": "assistant", "timestamp": ts(2 * k + 1), "message": {
                "id": f"m{n}.{k}", "model": "made-up-model", "usage": {"input_tokens": k, "output_tokens": 1},
                "content": [{"type": "text", "text": text()}, {"type": "tool_use", "id": tid, "name": "Bash", "input": {"command": text()}}]}})
            lines.append({"type": "user", "timestamp": ts(2 * k + 2), "message": {"content": [
                {"type": "tool_result", "tool_use_id": tid, "content": text(), "is_error": rng.random() < 0.2}]}})
        if rng.random() < 0.3:
            lines.append({"type": "ai-title", "aiTitle": "title " + text()})
        out = []
        for e in lines:
            line = json.dumps(e, ensure_ascii=rng.random() < 0.5).encode()
            out.append(line + rng.choice([b"\n", b"\n", b"\n", b"\r\n", b"\r", b"\xe2\x80\xa8"]))
            if rng.random() < 0.15:  # noise: a broken line, a raw line separator, invalid UTF-8
                out.append(rng.choice([b"{broken", b'{"type":"progress","t":"a\xe2\x80\xa8b"}', b"\xff\xfe", b""]) + b"\n")
        return b"".join(out)

    def test_it_sends_what_reading_everything_sends(self):
        turns = 0
        for seed in range(12):
            rng = random.Random(seed)
            for d in (self.state_new, self.state_old):
                shutil.rmtree(d, ignore_errors=True)
            data, n, unfinished = b"", 0, b""
            self.transcript.write_bytes(b"")
            for step in range(10):
                if step == 6 and seed % 3 == 0:  # replaced: another transcript under the same name
                    data, n = b"", 100
                for _ in range(rng.randint(0, 3)):
                    data += unfinished
                    unfinished = b""
                    data += self.turn(rng, n)
                    n += 1
                if rng.random() < 0.3:  # cut mid-line, finished at the next step
                    cut = rng.randint(1, len(data)) if data else 0
                    data, unfinished = data[:cut], data[cut:]
                self.transcript.write_bytes(data)
                self.down = rng.random() < 0.2
                old, new = self.both()
                self.assertEqual(new, old, f"seed {seed}, step {step}")
                turns += sum(1 for b in new for s in b["resourceSpans"][0]["scopeSpans"][0]["spans"] if "parentSpanId" not in s)
        self.assertGreater(turns, 100)

    def lengths(self):
        """The length of each text the hook redacts."""
        seen = []
        real = MadeUpRedactor.__call__
        return seen, mock.patch.object(MadeUpRedactor, "__call__", lambda r, text: seen.append(len(text)) or real(r, text))

    def test_a_codex_log_is_sent_turn_by_turn_and_no_turn_twice(self):
        # Codex's Stop hook, and agent_client.py after a turn it ran, give the session's rollout as the transcript.
        thread = "00000000-0000-7000-8000-00000000000c"
        at = lambda s: f"2026-01-01T00:00:{s:02d}.000Z"

        def turn(n, second):
            return [
                {"timestamp": at(second), "type": "event_msg", "payload": {"type": "item_completed", "turn_id": f"turn-{n}", "item": {
                    "type": "UserMessage", "content": [{"type": "text", "text": f"made-up prompt {n}"}]}}},
                {"timestamp": at(second + 2), "type": "response_item", "payload": {"type": "message", "role": "assistant",
                                                                                 "content": [{"type": "output_text", "text": f"reply {n}"}]}},
                {"timestamp": at(second + 2), "type": "token_usage_record", "payload": {
                    "response_id": f"resp_{n}", "usage": {"input_tokens": 10, "output_tokens": 2}}},
                {"timestamp": at(second + 3), "type": "event_msg", "payload": {"type": "task_complete", "turn_id": f"turn-{n}"}},
            ]
        meta = [{"timestamp": at(0), "type": "session_meta", "payload": {"id": thread, "cwd": "/repo", "cli_version": "0.0"}},
                {"timestamp": at(0), "type": "turn_context", "payload": {"model": "gpt-made-up", "effort": "low"}}]
        text = lambda entries: "".join(json.dumps(e) + "\n" for e in entries).encode()
        rollout = self.transcript.parent / f"rollout-2026-01-01T00-00-00-{thread}.jsonl"
        sync.save_manifest(thread, {"session_id": thread, "log": {"sha256": "0" * 64}})
        with mock.patch.object(sync, "STATE", self.state_new):
            rollout.write_bytes(text(meta + turn(1, 1) + turn(2, 10)))
            self.assertEqual(sync.hook_export(rollout, self.r), 2)
            self.assertEqual(sync.hook_export(rollout, self.r), 0)
            rollout.write_bytes(text(meta + turn(1, 1) + turn(2, 10) + turn(3, 20)))
            self.assertEqual(sync.hook_export(rollout, self.r, live=True), 0)  # the last turn may still be running
            self.assertEqual(sync.hook_export(rollout, self.r), 1)
            self.assertEqual(sync.langfuse_state(thread)["exported"], sorted(f"codex-turn-{n}-{i}" for n, i in ((1, 2), (2, 6), (3, 10))))
        names = [s["name"] for b in self.sent for s in b["resourceSpans"][0]["scopeSpans"][0]["spans"] if "parentSpanId" not in s]
        self.assertEqual(names, ["turn 1", "turn 2", "turn 3"])

    def test_it_reads_only_what_follows_the_cursor(self):
        rng = random.Random(1)
        first, second = self.turn(rng, 0) + self.turn(rng, 1), self.turn(rng, 2)
        unix = lambda b: b.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        first, second = unix(first), unix(second)
        self.transcript.write_bytes(first)
        seen, patch = self.lengths()
        with mock.patch.object(sync, "STATE", self.state_new), patch:
            self.assertEqual(sync.hook_export(self.transcript, self.r), 2)
            self.transcript.write_bytes(first + second)
            self.assertEqual(sync.hook_export(self.transcript, self.r), 1)
            self.assertEqual(sync.hook_export(self.transcript, self.r), 0)
        self.assertEqual(seen[2:], [len(second.decode(errors="replace")), 0])  # the first read is in two calls
        names = [s["name"] for b in self.sent for s in b["resourceSpans"][0]["scopeSpans"][0]["spans"] if "parentSpanId" not in s]
        self.assertEqual(names, ["turn 1", "turn 2", "turn 3"])

    def test_it_reads_everything_when_the_cursor_cannot_be_trusted(self):
        rng = random.Random(2)
        data = self.turn(rng, 0).replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        self.transcript.write_bytes(data)
        with mock.patch.object(sync, "STATE", self.state_new):
            sync.hook_export(self.transcript, self.r)
            changed = data.replace(b"10:00:00", b"10:00:01", 1)  # same length, other bytes
            for label, content, patch in (
                    ("replaced", changed, mock.patch.dict("os.environ", {})),
                    ("--full", changed, mock.patch.dict("os.environ", {"LLM_TRACES_FULL": "1"})),
                    ("other tools", changed, mock.patch.object(sync, "tools_digest", return_value="other")),
                    ("other rules", changed, mock.patch.object(MadeUpRedactor, "fingerprint", return_value="other"))):
                self.transcript.write_bytes(content)
                seen, counting = self.lengths()
                with patch, counting:
                    sync.hook_export(self.transcript, self.r)
                self.assertEqual(sum(seen), len(content.decode(errors="replace")), label)

    def test_the_state_keeps_what_else_it_records(self):
        self.state_new.mkdir()
        (self.state_new / "s1.json").write_text(json.dumps({"exported": ["x"], "complete": "c" * 64}))
        self.transcript.write_bytes(self.turn(random.Random(3), 0))
        with mock.patch.object(sync, "STATE", self.state_new):
            sync.hook_export(self.transcript, self.r)
            state = sync.langfuse_state("s1")
        self.assertEqual(state["complete"], "c" * 64)
        self.assertIn("x", state["exported"])
        self.assertEqual(len(state["exported"]), 2)
        self.assertEqual(state["hook_cursor"]["turns"], 1)

    def run_hook(self, transcript):
        with mock.patch("sys.stdin", io.StringIO(json.dumps({"transcript_path": str(transcript)}))), \
                mock.patch.object(sync, "Redactor", MadeUpRedactor), mock.patch("sys.stderr", io.StringIO()):
            sync.cmd_hook()

    def roots(self):
        return {s["spanId"]: s for b in self.sent for s in b["resourceSpans"][0]["scopeSpans"][0]["spans"]
                if "parentSpanId" not in s}

    def test_a_failed_send_is_marked_until_one_succeeds(self):
        """Langfuse down, or the hook killed after its POST but before it saved its state: the session
        stays marked (check warns, langfuse --all retries), and a later hook sends every turn under the
        same ids, so nothing is lost and a resend overwrites rather than duplicates."""
        sid = str(uuid.UUID(int=7))
        transcript = self.transcript.with_name(f"{sid}.jsonl")
        rng = random.Random(5)
        unix = lambda b: b.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        turns = [unix(self.turn(rng, n)) for n in range(3)]
        real = sync.export_langfuse

        def killed_after_post(*a, **k):
            real(*a, **k)  # the POST went through...
            raise SystemExit("killed")  # ...and the hook died before export_langfuse returned
        with mock.patch.object(sync, "STATE", self.state_new):
            transcript.write_bytes(turns[0])
            self.run_hook(transcript)
            self.assertEqual(sync.hook_unsent(), [])
            transcript.write_bytes(b"".join(turns[:2]))
            self.down = True
            self.run_hook(transcript)
            self.assertEqual([s for s, _ in sync.hook_unsent()], [sid])
            self.assertEqual(sync.hook_unsent(older_than=sync.HOOK_GRACE), [])  # too recent for check
            self.assertIn(sid, sync.langfuse_todo())
            self.down = False
            transcript.write_bytes(b"".join(turns))
            with mock.patch.object(sync, "export_langfuse", killed_after_post):
                with self.assertRaises(SystemExit):
                    self.run_hook(transcript)
            self.assertEqual([s for s, _ in sync.hook_unsent()], [sid])
            before = len(self.roots())
            self.run_hook(transcript)
            self.assertEqual(sync.hook_unsent(), [])
        names = sorted(s["name"] for s in self.roots().values())
        self.assertEqual(names, ["turn 1", "turn 2", "turn 3"])
        self.assertEqual(len(self.roots()), before)  # the retry resent turns 2-3 under the ids already sent

    def test_a_session_that_wrote_no_transcript_is_not_marked(self):
        missing = self.transcript.with_name(f"{uuid.UUID(int=25)}.jsonl")  # SessionEnd of a session with no message
        with mock.patch.object(sync, "STATE", self.state_new):
            self.run_hook(missing)
            self.assertEqual(sync.hook_unsent(), [])
        self.assertEqual(self.sent, [])

    def test_a_manual_send_of_a_running_session_keeps_its_last_turn(self):
        sid = str(uuid.UUID(int=8))
        transcript = self.transcript.with_name(f"{sid}.jsonl")
        rng = random.Random(6)
        unix = lambda b: b.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
        transcript.write_bytes(b"".join(unix(self.turn(rng, n)) for n in range(2)))
        sync.save_manifest(sid, {"session_id": sid, "log": {"sha256": "0" * 64}})
        with mock.patch.object(sync, "STATE", self.state_new), \
                mock.patch.object(sync, "claude_project_dir", return_value=transcript.parent), \
                mock.patch.object(sync, "Redactor", MadeUpRedactor):
            self.assertEqual(sync.cmd_langfuse([f"{sid}:live"]), 0)
            self.assertEqual(sorted(s["name"] for s in self.roots().values()), ["turn 1"])
            self.assertIn(sid, sync.langfuse_todo())  # not marked done while its last turn is held back
            os.utime(transcript, (time.time() - 3600,) * 2)
            self.assertEqual(sync.cmd_langfuse([sid]), 0)  # written long enough ago: not live
        self.assertEqual(sorted(s["name"] for s in self.roots().values()), ["turn 1", "turn 2"])

    def test_check_warns_about_a_hook_that_did_not_finish(self):
        sid = str(uuid.UUID(int=9))
        self.state_new.mkdir()
        (self.state_new / f"{sid}.json").write_text(json.dumps({"exported": [], "hook_unsent": "2026-11-01T00:00:00+00:00"}))
        (self.state_new / "scan-cache.json").write_text(json.dumps({"hook_unsent": "not a session"}))
        with mock.patch.object(sync, "STATE", self.state_new):
            self.assertEqual(sync.hook_unsent(older_than=sync.HOOK_GRACE), [(sid, "2026-11-01T00:00:00+00:00")])

    def test_one_langfuse_command_sends_several_sessions_and_names_those_left(self):
        a, b, c = (str(uuid.UUID(int=n)) for n in (21, 22, 23))
        sent = []

        def send(sid, live):
            if sid == b:
                raise OSError("connection refused")
            sent.append((sid, live))
        with mock.patch.object(sync, "langfuse_send", send):
            self.assertEqual(sync.cmd_langfuse([a, f"{c}:live", a]), 0)
            self.assertEqual(sent, [(a, None), (c, True)])  # each once, in order, :live kept per session
            sent.clear()
            err = io.StringIO()
            with contextlib.redirect_stderr(err), mock.patch.object(sync, "log", lambda m: print(m, file=err)):
                self.assertEqual(sync.cmd_langfuse([a, b, c]), 1)
        self.assertEqual(sent, [(a, None)])  # the first failure stops it
        self.assertIn(f"python3 llm-dlc/tools/sync.py langfuse {b} {c}", err.getvalue())

    def test_a_session_with_nothing_to_send_is_not_warned_about_again(self):
        sid = str(uuid.UUID(int=24))  # its hook failed, and neither its transcript nor a log of it exists
        self.state_new.mkdir()
        (self.state_new / f"{sid}.json").write_text(json.dumps({"exported": [], "hook_unsent": "2026-11-01T00:00:00+00:00"}))
        with mock.patch.object(sync, "STATE", self.state_new), \
                mock.patch.object(sync, "claude_project_dir", return_value=self.transcript.parent), \
                contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(sync.cmd_langfuse([sid]), 0)
            self.assertEqual(sync.hook_unsent(), [])
        self.assertIn("nothing to send", err.getvalue())

    def test_lines_in_counts_what_the_redactor_reads(self):
        rng = random.Random(4)
        for _ in range(300):
            raw = made_up_transcript(rng, rng.randint(0, 3))
            for piece in raw.split(b"\n"):
                for line in (piece, piece + b"\n"):
                    self.assertEqual(sync.lines_in(line), len(sync.decoded(line).splitlines()), line)
                    self.assertEqual(sync.lines_in(line), self.r(sync.decoded(line)).count(b"\n"), line)


class Uploads(unittest.TestCase):
    """cmd_upload, several logs at once against a made-up CDN and wrangler: it uploads and refuses
    what the serial loop it replaced did, reads check's caches, and keeps a durable record."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / "wrangler.js").write_text("")
        self.cdn, self.lock = {}, threading.Lock()
        self.active, self.peak, self.put_log, self.latency = Counter(), Counter(), [], (0.0, 0.0)
        self.overlap = {}
        self.serve_garbage, self.interrupt_at = set(), None
        self.patches = [mock.patch.object(sync, "REPO", root), mock.patch.object(sync, "TRACES", root / "traces"),
                        mock.patch.object(sync, "WRANGLER", root / "wrangler.js"),
                        mock.patch.object(sync, "Redactor", MadeUpRedactor),
                        mock.patch.object(sync, "has_jj", return_value=False),
                        mock.patch.object(sync, "fetch_log", self.fetch),
                        mock.patch.object(sync, "wrangler_holds", self.holds),
                        mock.patch.object(sync, "wrangler_put", self.put)]
        for p in self.patches:
            p.start()
        self.fresh_machine()

    def fresh_machine(self):
        """A machine that has uploaded and scanned nothing: no cache, no upload record, no publication on record (a
        later run's manifests would read it as already public) and an empty detection store."""
        for f in (sync.SCAN_CACHE, sync.CHECK_CACHE, redactor.CheckCache.verified_store(sync.CHECK_CACHE),
                  sync.UPLOADS, *sync.STATE.glob(detections.NAME + "*")):
            f.unlink(missing_ok=True)
        shutil.rmtree(sync.STATE / "facts", ignore_errors=True)
        promotion._PUBLISHED.clear()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def busy(self, what, seconds):
        with self.lock:
            self.active[what] += 1
            self.peak[what] = max(self.peak[what], self.active[what])
            pair = self.overlap.get(what)
            if pair and self.active[what] == 2:
                pair.set()
        # Let the second worker enter even on a busy host. A serial uploader still fails the peak check.
        if pair and not pair.wait(timeout=3):
            pair.set()  # time out only once
        time.sleep(seconds)
        with self.lock:
            self.active[what] -= 1

    def fetch(self, url):
        self.busy("read", self.latency[0])
        if url not in self.cdn:
            raise OSError("made-up 404")
        # The bucket and what the CDN serves of it are two things: a stale or broken edge serves other bytes under a
        # name whose object is whole. (Until 2026-12-03 this fixture had the put itself store the garbage, and the
        # test below passed only because the next put wrote over it, which the real bucket's S3 path never does.)
        return b"garbage\n" if url in self.serve_garbage else gzip.decompress(self.cdn[url])

    def holds(self, key, path):
        """What the made-up bucket answers the fallback before it puts (sync.wrangler_holds)."""
        url = sync.CDN_BASE + key[len(sync.CDN_BUCKET):]
        with self.lock:
            return "absent" if url not in self.cdn else "same" if self.cdn[url] == path.read_bytes() else "other"

    def put(self, key, path):
        url = sync.CDN_BASE + key[len(sync.CDN_BUCKET):]
        if url == self.interrupt_at:
            raise KeyboardInterrupt
        self.busy("put", self.latency[1])
        with self.lock:
            assert url not in self.cdn, f"a put wrote over {url}"
            self.put_log.append(url)
            self.cdn[url] = path.read_bytes()
        return sync.subprocess.CompletedProcess([], 0, "", "")

    def fixture(self, logs=4):
        """Two sessions: clean logs, one with a made-up public IP (a warning), one with a made-up
        secret (refused), one only on the CDN, one nowhere, one already uploaded, a subagent's."""
        line = lambda n, text: json.dumps({"type": "user", "n": n, "text": text}) + "\n"
        body = [line(n, "made-up line %d" % n) for n in range(logs)]
        clean = [sync.store_log("s1", "".join(body[:n + 1]).encode())["sha256"] for n in range(logs)]
        warned = sync.store_log("s1", ("".join(body) + line(9, "at " + "203.0." + "113.7")).encode())["sha256"]
        leaked = sync.store_log("s1", line(10, "key " + SECRET).encode())["sha256"]
        remote = sync.sha256(line(11, "on the CDN only").encode())
        self.cdn[sync.log_url("s1", remote)] = gzip.compress(line(11, "on the CDN only").encode())
        nowhere = sync.sha256(b"never stored\n")
        done = sync.store_log("s1", line(12, "uploaded before").encode())["sha256"]
        sub = sync.store_log("s2", line(1, "subagent").encode())["sha256"]
        commits = [{"change_id": f"c{i}", "log_sha256": sha} for i, sha in enumerate(clean + [warned, leaked, remote, nowhere, done])]
        sync.save_manifest("s1", {"schema": sync.SCHEMA, "commits": commits, "subagents": [],
                                  "logs": {c["log_sha256"]: ({"url": "made-up"} if c["log_sha256"] == done else {}) for c in commits}})
        sync.save_manifest("s2", {"schema": sync.SCHEMA, "commits": [], "subagents": [{"log": {"sha256": sub}}], "logs": {sub: {}}})
        return {"clean": clean, "warned": warned, "leaked": leaked, "remote": remote, "nowhere": nowhere, "sub": sub, "done": done}

    def reference(self):
        """The serial loop cmd_upload replaced, with upload_log as it was (d668466)."""
        failed, redact = 0, MadeUpRedactor()
        for sid, m in sync.all_manifests().items():
            wanted = {c["log_sha256"] for c in m.get("commits", []) if c.get("log_sha256")}
            wanted |= {s["log"]["sha256"] for s in m.get("subagents", [])}
            logs = m.setdefault("logs", {})
            for sha in sorted(wanted):
                if logs.get(sha, {}).get("url"):
                    continue
                url = sync.log_url(sid, sha)
                try:
                    if not sync.remote_matches(url, sha):
                        path = sync.log_path(sid, sha)
                        if not path.exists():
                            raise FileNotFoundError(f"log {sha[:12]} of {sid} is neither stored locally nor on the CDN")
                        data = gzip.decompress(path.read_bytes()).decode(errors="replace")
                        if leaks := redact.leaks(data):
                            raise RuntimeError(f"refusing to upload log {sha[:12]} of {sid}: unredacted {leaks}")
                        for warning in redact.review(data):
                            print(f"warn  {sid[:8]}/{sha[:12]}: {warning}")
                        self.put(f"{sync.CDN_BUCKET}/raw-traces/{sid}/{sha}.jsonl.gz", path)
                        if not sync.remote_matches(url, sha):
                            raise RuntimeError(f"uploaded {url} but the CDN does not serve content with sha256 {sha}")
                    logs.setdefault(sha, {})["url"] = url
                    print(f"uploaded {url}")
                except (OSError, RuntimeError) as e:
                    print(f"ERROR {e}", file=sys.stderr)
                    failed += 1
            sync.save_manifest(sid, m)
        return 1 if failed else 0

    def run_upload(self, upload, **env):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict("os.environ", env), mock.patch("sys.stdout", out), mock.patch("sys.stderr", err):
            code = upload()
        return code, sorted(out.getvalue().splitlines()), sorted(err.getvalue().splitlines())

    def outcome(self, upload, **env):
        code, out, err = self.run_upload(upload, **env)
        return code, out, err, sync.all_manifests(), dict(self.cdn)

    def test_it_uploads_and_refuses_what_the_serial_loop_did(self):
        logs = self.fixture()
        saved, cdn = Path(self.tmp.name) / "saved", dict(self.cdn)
        shutil.copytree(sync.TRACES, saved)
        expected = self.outcome(self.reference)
        self.assertEqual(expected[0], 1)
        self.assertTrue(any("unredacted ['local-secret']" in e for e in expected[2]))
        self.assertTrue(any("neither stored locally nor on the CDN" in e for e in expected[2]))
        self.assertTrue(any(line.startswith("warn  s1/" + logs["warned"][:12]) for line in expected[1]))
        for jobs, puts in (("1", "1"), ("4", "1"), ("4", "3"), ("16", "16")):
            shutil.rmtree(sync.TRACES)
            shutil.copytree(saved, sync.TRACES)
            self.cdn = dict(cdn)
            self.fresh_machine()
            self.assertEqual(self.outcome(sync.cmd_upload, LLM_TRACES_UPLOAD_JOBS=jobs, LLM_TRACES_PUT_JOBS=puts),
                             expected, (jobs, puts))

    def sealed(self, text, redact=None):
        """A session with one commit whose log is `text` as `redact` seals it: (log, its content)."""
        data = (redact or KeyedRedactor())(text)
        sha = sync.store_log("s1", data)["sha256"]
        sync.save_manifest("s1", {"schema": sync.SCHEMA, "commits": [{"change_id": "c1", "log_sha256": sha}], "subagents": [], "logs": {sha: {}}})
        return sha, data

    def test_pre_policy_query_hashes_and_approved_legacy_markers_publish_only_the_scrubbed_successor(self):
        value = hashlib.sha256(b"historical fixture").hexdigest()
        key = hashlib.sha256(b"a made-up key for these tests").digest()
        old = redaction_rules.marker("long-token", redaction_rules.finding_id("long-token", value, key))
        prefix = "https://mirror.invalid/?build="
        raw = json.dumps({"text": prefix + value + " and " + prefix + old}) + "\n"
        named, original = self.sealed(raw, lambda s: s.encode())
        with mock.patch.object(sync, "Redactor", KeyedRedactor), mock.patch.object(KeyedRedactor, "approved", [("long-token", value)]):
            # Replay the stored detection in a fresh cache, then extend the same session.
            reader = KeyedRedactor()
            scans = sync.ScanCache(reader)
            self.assertTrue(scans.hits("s1", named, original)["queryHashes"])
            other = sync.ScanCache(reader)
            cached = other.hits("s1", named, lambda: self.fail("stored detection was missed"), len(original))
            self.assertTrue(reader.reseals(cached))
            extended = original + b'{"text":"ordinary page"}\n'
            self.assertTrue(other.hits("s1", sync.sha256(extended), extended)["queryHashes"])
            self.assertFalse(reader.cached_leaks(cached))
            rewritten, restored, _ = reader.resealed(original)
            self.assertNotIn(value.encode(), rewritten)
            self.assertEqual(restored, 0)
            with mock.patch.object(sync, "withdrawn_logs", return_value={("s1", sync.sha256(rewritten))}):
                self.assertEqual(self.run_upload(sync.cmd_upload)[0], 1)
                self.assertEqual(self.put_log, [])
            code, out, err = self.run_upload(sync.cmd_upload)
            self.assertEqual((code, err), (0, []), out)
            successor = sync.all_manifests()["s1"]["logs"][named]["resealed"]
            self.assertEqual(set(self.cdn), {sync.log_url("s1", successor)})
            sent = gzip.decompress(next(iter(self.cdn.values())))
            self.assertEqual(json.loads(sent)["text"], (prefix + redaction_rules.QUERY_HASH_MARKER + " and "
                                                       + prefix + redaction_rules.QUERY_HASH_MARKER))
            self.assertEqual(sync.sha256(sent), successor)
            self.assertEqual(gzip.decompress(sync.log_path("s1", named).read_bytes()), original)
            self.assertEqual(self.run_upload(sync.cmd_upload)[0], 0)
            self.assertEqual(len(self.put_log), 1)
            # A raw credential alongside a query hash must still stop the historical upload.
            self.sealed(json.dumps({"text": prefix + value + " " + SECRET}) + "\n", lambda s: s.encode())
            blocked, _, _ = self.run_upload(sync.cmd_upload)
            self.assertNotEqual(blocked, 0)
            self.assertEqual(len(self.put_log), 1)

    def test_an_approval_puts_a_value_back_in_a_log_not_uploaded_yet_and_a_published_log_keeps_its_bytes(self):
        ip, other = "203.0." + "113.7", "203.0." + "113.8"
        text = json.dumps({"type": "user", "text": f"section {ip} and {other}"}) + "\n" + json.dumps({"n": 2, "text": "plain"}) + "\n"
        with mock.patch.object(sync, "Redactor", KeyedRedactor):
            named, data = self.sealed(text)
            self.assertNotIn(ip.encode(), data)
            # The same log was published before the approval, for another commit: on the CDN, with its URL on record.
            published = sync.store_log("s1", data + b'{"later":1}\n')["sha256"]
            self.cdn[sync.log_url("s1", published)] = sync.log_path("s1", published).read_bytes()
            m = sync.all_manifests()["s1"]
            m["commits"].append({"change_id": "c0", "log_sha256": published})
            m["logs"][published] = {"url": sync.log_url("s1", published)}
            sync.save_manifest("s1", m)
            before = dict(self.cdn)
            with mock.patch.object(KeyedRedactor, "approved", [("public-ip", ip)]):  # a person approves, on a list no test shares
                code, out, err = self.run_upload(sync.cmd_upload)
                again = sync.sha256(KeyedRedactor()(text))  # the log as sealing under the approval gives it
                self.assertEqual((code, err), (0, []))
                self.assertEqual(self.put_log, [sync.log_url("s1", again)])
                self.assertEqual(gzip.decompress(self.cdn[sync.log_url("s1", again)]), KeyedRedactor()(text))
                self.assertIn(ip.encode(), gzip.decompress(self.cdn[sync.log_url("s1", again)]))
                self.assertNotIn(other.encode(), gzip.decompress(self.cdn[sync.log_url("s1", again)]))  # nobody approved that one
                self.assertEqual({url: data for url, data in self.cdn.items() if url in before}, before)  # what was public is as it was
                self.assertNotIn(sync.log_url("s1", named), self.cdn)  # the log as the commit names it never goes out
                self.assertTrue(any(f"s1/{named[:12]}: sealed again as {again[:12]} before its upload: 1 marker(s) put back" in line for line in out), out)
                logs = sync.all_manifests()["s1"]["logs"]
                self.assertEqual((logs[named]["resealed"], logs[named].get("url"), logs[again]["url"]), (again, None, sync.log_url("s1", again)))
                self.assertEqual((logs[again]["bytes"], logs[again]["lines"]), (len(KeyedRedactor()(text)), 2))
                facts = promotion.publications(sync.services())
                self.assertEqual((facts["s1", "sha256:" + named]["disposition"], facts["s1", "sha256:" + named]["as"], facts["s1", "sha256:" + named]["restored"]),
                                 ("resealed", "sha256:" + again, 1))
                self.assertEqual(facts["s1", "sha256:" + again]["disposition"], "public")
                self.assertEqual(promotion.resealed(sync.services()), {("s1", named): again})
                # A manifest that does not say so yet (another workspace's) learns it from the facts, as it learns a URL.
                bare = sync.with_publications("s1", {"logs": {named: {}}})["logs"]
                self.assertEqual((bare[named]["resealed"], bare[again]["url"]), (again, sync.log_url("s1", again)))
                # Nothing is left to upload, `check` has no error and says what happened, and a push finds the commit's log published.
                self.assertEqual((self.run_upload(sync.cmd_upload)[0], self.put_log), (0, [sync.log_url("s1", again)]))
                m = {**sync.all_manifests()["s1"], "log": {"sha256": named}, "stats": {"usage": {}}}
                with mock.patch.object(sync, "metrics_problems", return_value=([], [])), mock.patch.object(sync, "remote_matches", return_value=True):
                    errors, warnings, notes, _ = sync.check_sessions({"s1": m}, KeyedRedactor(), remote=False)
                self.assertEqual((errors[:-1], warnings), ([], []), errors)  # (the made-up session has no summary.md: its one error)
                self.assertIn(f"s1: log {named[:12]} was sealed again before its upload and is published as {again[:12]}", notes)
                self.assertEqual(sync.published_as(m["logs"], named), (again, sync.log_url("s1", again)))

    def test_a_log_made_before_policy_10_is_marked_before_its_upload(self):
        ip = "203.0." + "113.7"
        text = json.dumps({"type": "user", "text": f"at {ip}"}) + "\n"
        with mock.patch.object(sync, "Redactor", KeyedRedactor):
            named, data = self.sealed(text, MadeUpRedactor())  # as every log was sealed until then: the value as found
            self.assertIn(ip.encode(), data)
            code, out, err = self.run_upload(sync.cmd_upload)
            again = sync.sha256(KeyedRedactor()(text))
        self.assertEqual((code, err, list(self.cdn)), (0, [], [sync.log_url("s1", again)]))
        self.assertNotIn(ip.encode(), gzip.decompress(self.cdn[sync.log_url("s1", again)]))
        self.assertTrue(any("0 marker(s) put back to a value a person approved, 1 value(s) of review kinds redacted" in line for line in out), out)
        self.assertFalse(any(line.startswith("warn") for line in out), out)  # until then: published as found, with a warning

    def test_a_value_put_back_into_what_the_rules_remove_leaves_the_log_as_it_was_sealed(self):
        ip = "203.0." + "113.7"
        text = json.dumps({"type": "user", "text": f"at {ip}"}) + "\n"
        with mock.patch.object(sync, "Redactor", KeyedRedactor), mock.patch.object(KeyedRedactor, "approved", [("public-ip", ip)]):
            named, data = self.sealed(text, KeyedRedactor.__mro__[1]() if False else redactor.Redactor(
                (PAIRS, USER), {}, (hashlib.sha256(b"a made-up key for these tests").digest().hex(), [], [])))
            with mock.patch.object(KeyedRedactor, "resealed", lambda self, log, restore=True: (
                    log + ("key " + SECRET + "\n").encode(), 1, 0) if restore else (log, 0, 0)):
                code, out, err = self.run_upload(sync.cmd_upload)
        self.assertEqual((code, err, list(self.cdn)), (0, [], [sync.log_url("s1", named)]))
        self.assertTrue(any("no value is put back in it" in line and "unredacted ['local-secret']" in line for line in out), out)
        self.assertNotIn("resealed", sync.all_manifests()["s1"]["logs"][named])

    def test_a_log_whose_restore_the_rules_refuse_is_still_sealed_again_for_what_nobody_approved(self):
        """A log of before policy 10 holds an address nobody approved, and the marker of an approved one where putting
        the value back makes a credential of it. Nothing is put back, and the address does not go out as found: until
        2026-12-04 the refusal dropped the marking too."""
        ip, other = "203.0." + "113.7", "203.0." + "113.8"
        key = hashlib.sha256(b"a made-up key for these tests").digest()
        quoted = redaction_rules.marker("public-ip", redaction_rules.finding_id("public-ip", ip, key))
        data = (json.dumps({"type": "user", "text": f"host {other}"}) + "\n" + json.dumps({"text": "pass" + f"word: {quoted}"}) + "\n").encode()
        sha = sync.store_log("s1", data)["sha256"]
        sync.save_manifest("s1", {"schema": sync.SCHEMA, "commits": [{"change_id": "c1", "log_sha256": sha}], "subagents": [], "logs": {sha: {}}})
        with mock.patch.object(sync, "Redactor", KeyedRedactor), mock.patch.object(KeyedRedactor, "approved", [("public-ip", ip)]):
            self.assertNotEqual(KeyedRedactor().leaks(KeyedRedactor().resealed(data)[0].decode()), [])  # put back, it is a credential
            code, out, err = self.run_upload(sync.cmd_upload)
        self.assertEqual((code, err, len(self.cdn)), (0, [], 1), out)
        sent = gzip.decompress(next(iter(self.cdn.values())))
        self.assertNotIn(other.encode(), sent)
        self.assertNotIn(ip.encode(), sent)
        self.assertIn(quoted.encode(), sent)  # the approved value's marker stays where it was
        self.assertTrue(any("no value is put back in it" in line for line in out), out)
        self.assertTrue(any("0 marker(s) put back to a value a person approved, 1 value(s) of review kinds redacted" in line for line in out), out)
        self.assertEqual(sync.all_manifests()["s1"]["logs"][sha]["resealed"], sync.sha256(sent))

    def test_a_withdrawal_of_the_log_a_log_was_sealed_again_as_stands_for_the_log_itself(self):
        """Sealed again, the log a commit names is the log that was withdrawn: no later upload publishes it a second time."""
        ip = "203.0." + "113.7"
        text = json.dumps({"type": "user", "text": f"section {ip}"}) + "\n"
        with mock.patch.object(sync, "Redactor", KeyedRedactor):
            named, _ = self.sealed(text)
            with mock.patch.object(KeyedRedactor, "approved", [("public-ip", ip)]):
                self.assertEqual(self.run_upload(sync.cmd_upload)[0], 0)
                again = sync.all_manifests()["s1"]["logs"][named]["resealed"]
                url = sync.log_url("s1", again)
                self.assertIn(url, self.cdn)
                # A person takes it down, with a reason: off the CDN, withdrawn in the manifest and on record (cmd_unpublish).
                del self.cdn[url]
                m = sync.all_manifests()["s1"]
                m["logs"][again] = {k: v for k, v in m["logs"][again].items() if k != "url"} | {"withdrawn": "it names a customer"}
                sync.save_manifest("s1", m)
                promotion.record_publication(sync.services(), "s1", again, "withdrawn", reason="it names a customer", occurrence="made-up")
                self.put_log.clear()
                code, out, err = self.run_upload(sync.cmd_upload)
                self.assertEqual((code, self.put_log, url in self.cdn), (0, [], False), (out, err))
                self.assertTrue(any("on record as withdrawn on this machine and are not uploaded" in line and named[:12] in line for line in out), out)
                # A workspace whose manifest knows nothing of it is refused by the uploader, which finds the same log again.
                sync.save_manifest("s1", {"schema": sync.SCHEMA, "commits": [{"change_id": "c1", "log_sha256": named}], "subagents": [], "logs": {named: {}}})
                code, out, err = self.run_upload(sync.cmd_upload)
                self.assertEqual((code, self.put_log, url in self.cdn), (1, [], False), (out, err))
                self.assertTrue(any("The withdrawal stands for this log too" in line for line in err), err)

    def test_a_log_on_record_as_withdrawn_is_sent_by_no_upload_whatever_this_manifest_says(self):
        logs = self.fixture()
        kept_back = logs["clean"][0]
        # Withheld in another workspace of the machine: this checkout's manifest says nothing of it, the fact does.
        promotion.record_publication(sync.services(), "s1", kept_back, "withdrawn", reason="it may name a customer", occurrence="made-up")
        code, out, err = self.run_upload(sync.cmd_upload)
        self.assertTrue(any("on record as withdrawn on this machine and are not uploaded" in line and kept_back[:12] in line for line in out), out)
        self.assertNotIn(sync.log_url("s1", kept_back), self.cdn)
        self.assertIn(sync.log_url("s1", logs["clean"][1]), self.cdn)  # the others went out as before
        self.assertIsNone(sync.all_manifests()["s1"]["logs"][kept_back].get("url"))
        # And the uploader itself refuses it, whoever asks.
        with self.assertRaisesRegex(RuntimeError, "on record as withdrawn"):
            sync.Uploader(MadeUpRedactor())("s1", kept_back)
        self.assertNotIn(sync.log_url("s1", kept_back), self.cdn)
        # One withheld after an upload began is refused at the put: the uploader asks again there.
        late, waiting = logs["clean"][2], sync.Uploader(MadeUpRedactor())
        del self.cdn[sync.log_url("s1", late)]
        promotion.record_publication(sync.services(), "s1", late, "withdrawn", reason="withheld while its upload waited", occurrence="made-up")
        with self.assertRaisesRegex(RuntimeError, "withdrawn on this machine while its upload waited"):
            waiting("s1", late)
        self.assertNotIn(sync.log_url("s1", late), self.cdn)

    def test_a_push_uploads_the_current_log_of_a_session_that_made_no_commit(self):
        empty = sync.store_log("s3", b"")["sha256"]
        sync.save_manifest("s3", {"schema": sync.SCHEMA, "commits": [], "subagents": [],
                                  "log": {"sha256": empty}, "logs": {empty: {}}})
        code, out, err = self.run_upload(sync.cmd_upload)
        self.assertEqual((code, out, err), (0, [], []), "only a push publishes a log no commit points at")
        self.assertIsNone(sync.all_manifests()["s3"]["logs"][empty].get("url"))
        code, out, err = self.run_upload(lambda: sync.cmd_upload(include_at=True))
        self.assertEqual(code, 0, err)
        self.assertEqual(sync.all_manifests()["s3"]["logs"][empty]["url"], sync.log_url("s3", empty))
        self.assertIn(sync.log_url("s3", empty), self.cdn)
        # A withdrawn copy retained in logs/ stays private even when a commit points at it.
        kept = sync.store_log("s3", b'{"sample":"historical"}\n')["sha256"]
        m = sync.load_manifest("s3")
        m["commits"] = [{"change_id": "past", "log_sha256": kept}]
        m["logs"][kept] = {"withdrawn": "private", "withheldOccurrence": "synthetic"}
        sync.save_manifest("s3", m)
        self.assertEqual(self.run_upload(lambda: sync.cmd_upload(include_at=True))[0], 0)
        self.assertNotIn(sync.log_url("s3", kept), self.cdn)
        self.assertTrue(sync.log_path("s3", kept).is_file())

    def made_up_r2(self):
        """A token file with made-up values, and a fake S3 endpoint that stores what is put."""
        creds = Path(self.tmp.name) / "r2-credentials"
        self.r2_key_id, self.r2_secret = "made" + "up" + "keyid" * 5, "made" + "up" + "secret" * 9
        creds.write_text(f"account_id={'ab' * 16}\naccess_key_id={self.r2_key_id}\nsecret_access_key={self.r2_secret}\n")
        self.r2_requests = []

        def urlopen(req, timeout=None):
            self.r2_requests.append(req)
            host = "ab" * 16 + ".r2.cloudflarestorage.com"
            assert req.full_url.startswith(f"https://{host}/{sync.CDN_BUCKET}/raw-traces/"), req.full_url
            if req.get_method() == "PUT":
                url = sync.CDN_BASE + req.full_url[len(f"https://{host}/{sync.CDN_BUCKET}"):]
                self.busy("put", self.latency[1])
                with self.lock:
                    self.put_log.append(url)
                    self.cdn[url] = req.data
            response = mock.MagicMock(status=200)
            response.__enter__.return_value = response
            return response
        return [mock.patch.object(trace_uploader, "R2_CREDENTIALS", creds),
                mock.patch.object(sync.urllib.request, "urlopen", side_effect=urlopen),
                mock.patch.object(sync, "wrangler_put", side_effect=AssertionError("wrangler used with an R2 token"))]

    def test_with_an_r2_token_puts_go_to_the_s3_api_and_upload_the_same(self):
        logs = self.fixture()
        saved, cdn = Path(self.tmp.name) / "saved", dict(self.cdn)
        shutil.copytree(sync.TRACES, saved)
        expected = self.outcome(sync.cmd_upload)
        shutil.rmtree(sync.TRACES)
        shutil.copytree(saved, sync.TRACES)
        self.cdn = dict(cdn)
        self.fresh_machine()
        with contextlib.ExitStack() as stack:
            for p in self.made_up_r2():
                stack.enter_context(p)
            # No OAuth login to share, so nothing of wrangler's limits a put: the host's transfer budget does, at two writes.
            self.assertEqual(sync.upload_jobs(), (sync.UPLOAD_JOBS, transfers.settings()["writes"]))
            self.assertEqual(transfers.settings()["writes"], 2)
            self.assertEqual(self.outcome(sync.cmd_upload), expected)
        puts = [r for r in self.r2_requests if r.get_method() == "PUT"]
        self.assertEqual(len(puts), len(logs["clean"]) + 2)  # the clean logs, the warned one, the subagent's
        for r in puts:
            headers = {k.lower(): v for k, v in r.header_items()}
            self.assertEqual(headers["x-amz-content-sha256"], hashlib.sha256(r.data).hexdigest())
            self.assertEqual(headers["content-type"], "application/gzip")
            self.assertIn(f"Credential={self.r2_key_id}/", headers["authorization"])
            self.assertNotIn(self.r2_secret, json.dumps(headers))

    def test_a_log_whose_name_the_cdn_serves_other_bytes_under_is_never_written_over(self):
        import urllib.error
        logs = self.fixture()
        taken = sync.log_url("s1", logs["clean"][0])
        other = gzip.compress(b"another log's bytes\n")
        self.cdn[taken] = other  # an object is under the log's name already, and it is not the log
        with contextlib.ExitStack() as stack:
            for p in self.made_up_r2():
                stack.enter_context(p)
            real = sync.urllib.request.urlopen.side_effect

            def urlopen(req, timeout=None):  # as R2 answers a create-if-absent put of a key that is there
                url = sync.CDN_BASE + req.full_url.split(f"/{sync.CDN_BUCKET}", 1)[1]
                if req.get_method() == "PUT" and url in self.cdn:
                    self.r2_requests.append(req)
                    raise urllib.error.HTTPError(req.full_url, 412, "Precondition Failed", {}, None)
                return real(req, timeout)
            sync.urllib.request.urlopen.side_effect = urlopen
            code, out, err = self.run_upload(sync.cmd_upload)
        puts = [r for r in self.r2_requests if r.get_method() == "PUT"]
        self.assertTrue(all({k.lower(): v for k, v in r.header_items()}["if-none-match"] == "*" for r in puts))  # every put only creates
        self.assertEqual(self.cdn[taken], other)  # nothing was written over
        self.assertTrue(any(f"log {logs['clean'][0][:12]} of s1: the CDN serves other bytes under its name" in e for e in err), err)
        self.assertIsNone(sync.load_manifest("s1")["logs"][logs["clean"][0]].get("url"))
        self.assertTrue(sync.load_manifest("s1")["logs"][logs["clean"][1]].get("url"))  # the others went up
        cases = [c for c in transfers.attention() if c["kind"] == "public"]
        self.assertEqual([c["subject"] for c in cases], [f"log s1/{logs['clean'][0]}"])  # and a person is shown it
        requests = transfers.report(1)["endpoints"][f"r2:{sync.CDN_BUCKET} PUT"]
        self.assertEqual(requests["outcomes"].get("exists"), 1)
        transfers.note_public(f"s1/{logs['clean'][0]}", None)

    def test_r2_signatures_match_the_aws_example(self):
        """AWS's documented SigV4 example (S3 GET Object with a Range header); its example keys are
        assembled here so that neither appears whole in the source."""
        class Documented(sync.R2Client):
            REGION = "us-east-1"
        c = Documented("0" * 32, "AKIA" + "IOSFODNN7" + "EXAMPLE", "wJalrXUtnFEMI/K7MDENG/" + "bPxRfiCYEXAMPLEKEY")
        c.host = "examplebucket.s3.amazonaws.com"
        h = c.signed_headers("GET", "/test.txt", {"Range": "bytes=0-9"}, hashlib.sha256(b"").hexdigest(),
                             datetime(2013, 5, 24, tzinfo=timezone.utc))
        self.assertTrue(h["Authorization"].endswith(
            "SignedHeaders=host;range;x-amz-content-sha256;x-amz-date, "
            "Signature=f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41"))

    def test_an_r2_error_names_its_code_and_no_key(self):
        stack = contextlib.ExitStack()
        patches = self.made_up_r2()
        stack.enter_context(patches[0])
        body = f"<Error><Code>SignatureDoesNotMatch</Code><AWSAccessKeyId>{self.r2_key_id}</AWSAccessKeyId></Error>".encode()
        error = sync.urllib.error.HTTPError("https://x", 403, "Forbidden", {}, io.BytesIO(body))
        # Closed here, not collected later inside another test, whose captured stderr its ResourceWarning would join.
        self.addCleanup(error.close)
        with stack, mock.patch.object(sync.urllib.request, "urlopen", side_effect=error):
            with self.assertRaises(RuntimeError) as raised:
                sync.R2Client.from_file().delete(sync.CDN_BUCKET, "raw-traces/s1/x.jsonl.gz")
        self.assertIn("HTTP 403 SignatureDoesNotMatch", str(raised.exception))
        self.assertNotIn(self.r2_key_id, str(raised.exception))

    def test_the_r2_keys_are_local_secrets(self):
        with contextlib.ExitStack() as stack:
            stack.enter_context(self.made_up_r2()[0])
            pairs, _ = sync.personal_literals()
        found = {lit for lit, _, _, kind in pairs if kind == "local-secret"}
        self.assertLessEqual({self.r2_key_id, self.r2_secret}, found)
        self.assertNotIn("ab" * 16, found)  # the account id is not a secret

    def test_reads_overlap_and_puts_stay_within_their_limit(self):
        self.fixture(logs=8)
        self.overlap = {what: threading.Event() for what in ("read", "put")}
        self.latency = (0.02, 0.05)
        self.run_upload(sync.cmd_upload, LLM_TRACES_UPLOAD_JOBS="4", LLM_TRACES_PUT_JOBS="2")
        self.assertEqual(self.peak["put"], 2)
        self.assertGreater(self.peak["read"], 1)
        self.assertLessEqual(self.peak["read"] + self.peak["put"], 4 + 2)

    def test_a_log_check_scanned_is_not_scanned_again(self):
        logs = self.fixture()
        r, scans, checks = MadeUpRedactor(), None, None
        scans, checks = sync.ScanCache(r), sync.CheckCache(r)
        for sid, sha in [("s1", sha) for sha in logs["clean"] + [logs["warned"], logs["leaked"]]] + [("s2", logs["sub"])]:
            actual, size, data, gz = checks.snapshot(sync.log_path(sid, sha))  # what check reads and scans
            scans.hits(sid, actual, data, size)
        scans.save()
        checks.save()
        scanned = mock.Mock(side_effect=AssertionError("scanned again"))
        with mock.patch.object(MadeUpRedactor, "raw_hits", scanned), \
                patch_both("decompress", mock.Mock(side_effect=AssertionError("decompressed again"))):
            code, out, err = self.run_upload(lambda: sync.cmd_upload())
        self.assertEqual(code, 1)  # the secret and the missing log, from the caches
        self.assertTrue(any("unredacted ['local-secret']" in e for e in err))
        self.assertTrue(any(line.startswith("warn  s1/" + logs["warned"][:12]) for line in out))
        self.assertEqual(sync.load_manifest("s2")["logs"][logs["sub"]]["url"], sync.log_url("s2", logs["sub"]))
        self.assertNotIn("url", sync.load_manifest("s1")["logs"][logs["leaked"]])
        for full, scans_expected in (("", 0), ("1", 7)):  # the same uploads again, from the caches, then without
            self.cdn.clear()
            shutil.rmtree(sync.STATE / "facts", ignore_errors=True)  # as on a machine that has no record of publishing them:
            promotion._PUBLISHED.clear()                             # a manifest read would otherwise give each its URL back
            for sid in ("s1", "s2"):
                m = sync.load_manifest(sid)
                sync.save_manifest(sid, {**m, "logs": {sha: i if sha == logs["done"] else {} for sha, i in m["logs"].items()}})
            scanned = mock.Mock(wraps=MadeUpRedactor().raw_hits)
            with mock.patch.object(MadeUpRedactor, "raw_hits", lambda self, text: scanned(text)):
                self.run_upload(sync.cmd_upload, LLM_TRACES_FULL=full)
            self.assertEqual(scanned.call_count, scans_expected, full)

    def test_a_log_whose_bytes_do_not_match_its_name_is_not_put(self):
        sha, data = self.sealed('{"text":"original"}\n')
        path = sync.log_path("s1", sha)
        checks = sync.CheckCache(MadeUpRedactor())
        checks.digest(path)
        checks.save()
        stored = sync.sha256(path.read_bytes())
        path.write_bytes(gzip.compress(data.replace(b"original", b"modified"), mtime=0))
        warm = sync.CheckCache(MadeUpRedactor())
        # Even an identity that would vouch for the original cannot authorize a PUT.
        warm.byte_cache.entries[redactor.stat_key(path, path.stat())] = stored
        self.assertEqual(warm.digest(path)[0], sha)
        uploader = sync.Uploader(MadeUpRedactor(), checks=warm)
        with self.assertRaisesRegex(RuntimeError, "its content does not match its name"):
            uploader("s1", sha)
        self.assertEqual(self.put_log, [])
        self.assertIsNone(uploader.record.state("s1", sha))
        self.assertNotIn("url", sync.load_manifest("s1")["logs"][sha])
        # A reseal must also verify what its destination returned for the new name.
        old, _ = self.sealed('{"text":"203.0.' + '113.5"}\n', lambda text: text.encode())
        uploader = sync.Uploader(KeyedRedactor(), place=lambda sid, data: path)
        with self.assertRaisesRegex(RuntimeError, "its content does not match its name"):
            uploader("s1", old)
        self.assertEqual(self.put_log, [])

    def test_the_transport_receives_the_gzip_that_was_checked(self):
        sha, _ = self.sealed('{"text":"original"}\n')
        path = sync.log_path("s1", sha)
        outgoing = path.read_bytes()
        uploader = sync.Uploader(MadeUpRedactor())
        mark = uploader.record.mark

        def replace_at_put(sid, digest, state):
            if state == "attempted":
                path.write_bytes(gzip.compress(b'{"text":"replacement"}\n', mtime=0))
            return mark(sid, digest, state)

        with mock.patch.object(uploader.record, "mark", replace_at_put):
            url = uploader("s1", sha)
        self.assertEqual(self.cdn[url], outgoing)
        self.assertNotEqual(path.read_bytes(), outgoing)

    def test_the_record_tells_attempted_from_verified(self):
        logs = self.fixture()
        record = sync.UploadRecord()
        bad = sync.log_url("s1", logs["clean"][1])
        self.serve_garbage.add(bad)
        # A case raised when the CDN served other bytes under a log's name is over once it serves the log, which the
        # uploader finds before it puts anything: the case used to stay for good.
        sync.transfers.note_public(f"s1/{logs['remote']}", "the CDN served other bytes under this log's name")
        self.run_upload(sync.cmd_upload)
        self.assertNotIn(f"log s1/{logs['remote']}", [c["subject"] for c in sync.transfers.attention()])
        record = sync.UploadRecord()
        self.assertEqual(record.state("s1", logs["clean"][1]), "attempted")  # put, never served
        self.assertEqual(record.state("s1", logs["clean"][0]), "verified")
        self.assertEqual(record.state("s1", logs["remote"]), "verified")  # found there
        self.assertIsNone(record.state("s1", logs["leaked"]))  # never attempted
        self.assertNotIn("url", sync.load_manifest("s1")["logs"][logs["clean"][1]])
        self.assertEqual(sync.UPLOADS.stat().st_mode & 0o777, 0o600)
        self.serve_garbage.clear()
        puts = list(self.put_log)
        code, out, err = self.run_upload(sync.cmd_upload)
        self.assertIn(f"1 log(s) an earlier push started to upload are looked for on the CDN first: s1/{logs['clean'][1][:12]}", out)
        self.assertEqual(sync.UploadRecord().state("s1", logs["clean"][1]), "verified")
        self.assertEqual(self.put_log, puts)  # found served: the object was whole all along, and nothing is put twice
        self.assertEqual(sync.load_manifest("s1")["logs"][logs["clean"][1]]["url"], bad)
        record = sync.UploadRecord()
        record.mark("s1", logs["clean"][1], None)
        self.assertIsNone(sync.UploadRecord().state("s1", logs["clean"][1]))

    def test_the_fallback_put_never_writes_over_an_object(self):
        """wrangler's put replaces what is under a name. The S3 path only creates, and so must the fallback: it asks
        the bucket first and sends nothing unless the name is free (VF-101 item 6)."""
        root = Path(self.tmp.name)
        mine, other = root / "mine.gz", root / "other.gz"
        mine.write_bytes(gzip.compress(b"a made-up log\n", mtime=0))
        other.write_bytes(gzip.compress(b"another made-up log\n", mtime=0))
        key, sent = "raw-traces/s1/" + "ab" * 32 + ".jsonl.gz", []

        def answers(code, said="", holding=None):
            def get(name, dest):
                self.assertEqual(name, f"{sync.CDN_BUCKET}/{key}")
                if holding is not None:
                    shutil.copyfile(holding, dest)
                return sync.subprocess.CompletedProcess([], code, "", said)
            return get

        def put(name, path):
            sent.append(name)
            return sync.subprocess.CompletedProcess([], 0, "", "")

        self.patches[-2].stop()  # the real wrangler_holds, over a made-up wrangler
        try:
            with mock.patch.object(sync, "wrangler_put", put):
                with mock.patch.object(sync, "wrangler_get", answers(0, holding=other)):
                    with self.assertRaisesRegex(RuntimeError, "holds other bytes under .*: nothing was written over"):
                        sync.put_log(key, mine)
                with mock.patch.object(sync, "wrangler_get", answers(0, holding=mine)):
                    sync.put_log(key, mine)  # there already, the same bytes: done, and nothing is sent
                with mock.patch.object(sync, "wrangler_get", answers(1, "made-up: connection reset")):
                    with self.assertRaisesRegex(RuntimeError, "could not say what the bucket holds .*connection reset.*nothing was put"):
                        sync.put_log(key, mine)
                with mock.patch.object(sync, "wrangler_get", side_effect=OSError("made-up: no node")):
                    with self.assertRaisesRegex(RuntimeError, "could not say what the bucket holds"):
                        sync.put_log(key, mine)
                self.assertEqual(sent, [])
                with mock.patch.object(sync, "wrangler_get", answers(1, "The specified key does not exist.")):
                    sync.put_log(key, mine)
                self.assertEqual(sent, [f"{sync.CDN_BUCKET}/{key}"])
        finally:
            self.patches[-2].start()

    def test_an_interrupted_push_keeps_the_urls_it_verified(self):
        logs = self.fixture()
        order = sorted(logs["clean"] + [logs["warned"]])  # one at a time, in this order
        before, stopped = order[:-2], order[-2]
        self.interrupt_at = sync.log_url("s1", stopped)
        with self.assertRaises(KeyboardInterrupt):
            self.run_upload(sync.cmd_upload, LLM_TRACES_UPLOAD_JOBS="1")
        m = sync.load_manifest("s1")
        for sha in before:
            self.assertEqual(m["logs"][sha]["url"], sync.log_url("s1", sha))
        self.assertNotIn("url", m["logs"][stopped])
        self.assertEqual(sync.UploadRecord().state("s1", stopped), "attempted")
        for state in sync.UploadRecord().entries.values():
            self.assertIn(state["state"], ("attempted", "verified"))
        verified = [k for k, v in sync.UploadRecord().entries.items() if v["state"] == "verified"]
        for key in verified:
            sid, sha = key.split("/")
            self.assertEqual(sync.load_manifest(sid)["logs"][sha].get("url"), sync.log_url(sid, sha))
        self.assertLessEqual(len(self.put_log), len(before) + 1)  # at most the one running when it stopped


    def test_after_an_interrupt_in_a_worker_no_other_put_starts(self):
        """The worker that took the interrupt is free at once and would start the next queued log before
        cmd_upload cancels it; the interrupt has to stop that put by itself, whatever the timing."""
        logs = self.fixture()
        first, second = sorted(logs["clean"])[:2]
        self.interrupt_at = sync.log_url("s1", first)
        uploader = sync.Uploader(MadeUpRedactor())
        with self.assertRaises(KeyboardInterrupt):
            uploader("s1", first)
        with self.assertRaises(sync.UploadStopped):
            uploader("s1", second)
        self.assertEqual(self.put_log, [])
        self.assertIsNone(sync.UploadRecord().state("s1", second))

class AtomicWrites(unittest.TestCase):
    def test_a_write_replaces_whole_and_leaves_nothing_behind(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "sub" / "file.json"
            sync.atomic_write(path, "made-up é\n")
            self.assertEqual(path.read_bytes(), "made-up é\n".encode())
            reference = Path(d) / "reference.json"
            reference.write_text("made-up é\n")
            self.assertEqual(path.stat().st_mode, reference.stat().st_mode)
            sync.atomic_write(path, b"\x00\xff", private=True)
            self.assertEqual(path.read_bytes(), b"\x00\xff")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

            with mock.patch("builtins.open", side_effect=OSError("made-up full disk")):
                with self.assertRaises(OSError):
                    sync.atomic_write(path, "lost")
            self.assertEqual(path.read_bytes(), b"\x00\xff")
            self.assertEqual(sorted(p.name for p in path.parent.iterdir()), ["file.json"])

    def test_writers_in_threads_never_share_a_temporary_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "shared.json"
            texts = [json.dumps({"writer": n, "pad": "x" * 50000}) for n in range(16)]
            threads = [threading.Thread(target=lambda t=t: [sync.atomic_write(path, t) for _ in range(20)]) for t in texts]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            self.assertIn(path.read_text(), texts)
            self.assertEqual(os.listdir(d), ["shared.json"])


class Perf(unittest.TestCase):
    def test_phases_nest_and_records_are_kept(self):
        perf = measure.Perf()
        with perf.phase("outer"):
            with perf.phase("inner"):
                perf.count("things", 2)
            with perf.phase("inner"):
                pass
        record = perf.record("demo")
        self.assertEqual(record["phases"]["outer/inner"]["calls"], 2)
        self.assertEqual(record["counters"], {"things": 2})
        with tempfile.TemporaryDirectory() as d, mock.patch.object(sync, "STATE", Path(d)), \
                mock.patch.object(sync, "PERF_LOG", Path(d) / "perf.jsonl"), mock.patch.object(sync, "perf", perf):
            sync.save_perf("demo")
            out = io.StringIO()
            with mock.patch("sys.stdout", out):
                sync.cmd_perf(["1", "demo"])
        self.assertIn("outer/inner", out.getvalue())

    def test_threads_count_and_nest_on_their_own(self):
        perf = measure.Perf()

        def work(n):
            with perf.phase("worker"):
                for _ in range(1000):
                    perf.count("things")
                with perf.phase("step %d" % (n % 2)):
                    time.sleep(0.01)

        with perf.phase("main"):
            threads = [threading.Thread(target=work, args=(n,)) for n in range(8)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        record = perf.record("demo")
        self.assertEqual(record["counters"], {"things": 8000})
        self.assertEqual(set(record["phases"]), {"main", "worker", "worker/step 0", "worker/step 1"})
        self.assertEqual(record["phases"]["worker"]["calls"], 8)


HOLDER = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import sync
sync.STATE, sync.REPO = Path(sys.argv[2]), Path(sys.argv[3])
with sync.Operation(sys.argv[4], exclusive=sys.argv[5] == "exclusive"):
    print("held", flush=True)
    sys.stdin.read()
"""

# hook-commit as the PostToolUse hook runs it, with `process` replaced by an interruption.
HOOK = """
import io, json, os, signal, sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import sync
sync.STATE, sync.REPO = Path(sys.argv[2]), Path(sys.argv[3])
how = sys.argv[4]
def interrupted(*a, **k):
    os.kill(os.getpid(), signal.SIGKILL if how == "kill" else signal.SIGTERM)
    time.sleep(5)
sync.process = interrupted
sys.stdin = io.StringIO(json.dumps({"transcript_path": str(sync.STATE / "made-up.jsonl"),
                                    "tool_input": {"command": "jj commit -m x"}}))
sync.main(["hook-commit"])
"""


class Coordinator(unittest.TestCase):
    """One lock per repository serializes the commands that change it, and a journal written before
    each step an interruption would leave half done lets the next operation recover it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state, self.repo = Path(self.tmp.name) / "state", Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        self.patches = [mock.patch.object(sync, "STATE", self.state), mock.patch.object(sync, "REPO", self.repo)]
        for x in self.patches:
            x.start()
        self.children = []

    def tearDown(self):
        for c in self.children:
            c.kill()
            c.wait()
            for f in (c.stdin, c.stdout):
                f.close()
        for x in self.patches:
            x.stop()
        self.tmp.cleanup()

    def hold(self, command, mode="exclusive"):
        import subprocess
        child = subprocess.Popen([sys.executable, "-c", HOLDER, str(Path(sync.__file__).parent), str(self.state),
                                  str(self.repo), command, mode], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.children.append(child)
        self.assertEqual(child.stdout.readline().strip(), "held")
        return child

    @cost("tool")
    def test_a_writer_waits_for_the_holder_and_names_it(self):
        child = self.hold("sync")
        with mock.patch("sys.stderr", io.StringIO()) as err, self.assertRaises(sync.Busy) as busy:
            with sync.Operation("commit", wait=0.3):
                pass
        self.assertIn(f"`sync.py sync` (pid {child.pid}", str(busy.exception))
        self.assertIn("waiting for `sync.py sync`", err.getvalue())
        got = []

        def wait():
            with mock.patch("sys.stderr", io.StringIO()), sync.Operation("commit"):
                got.append(time.monotonic())
        t, released = threading.Thread(target=wait), None
        t.start()
        time.sleep(0.3)
        self.assertEqual(got, [])
        released = time.monotonic()
        child.stdin.close()
        t.join(10)
        self.assertEqual(len(got), 1)
        self.assertGreaterEqual(got[0], released)

    @cost("tool")
    def test_readers_share_and_exclude_writers(self):
        self.hold("check", "shared")
        with sync.Operation("scan", exclusive=False, wait=0.3):
            pass
        with mock.patch("sys.stderr", io.StringIO()) as err, self.assertRaises(sync.Busy):
            with sync.Operation("sync", wait=0.3):
                pass
        self.assertIn("a `sync.py check` or `scan`", err.getvalue())

    @cost("tool")
    def test_a_lock_dies_with_its_holder(self):
        child = self.hold("push")
        child.kill()
        child.wait()
        with sync.Operation("commit", wait=0.5):
            pass

    def test_an_operation_in_progress_is_not_entered_twice(self):
        with sync.Operation("push") as outer, sync.Operation("sync", wait=0.1) as inner:
            self.assertIs(inner, outer)
        self.assertIsNone(sync.operation)

    def test_the_journal_is_empty_when_nothing_is_under_way(self):
        self.assertIsNone(sync.journal("sync"))  # outside an operation there is none
        with sync.Operation("commit") as op:
            with sync.journaled("describe", summary="Made-up summary") as key:
                self.assertEqual(json.loads(op.journal_path.read_text())["steps"][key]["kind"], "describe")
            self.assertFalse(op.journal_path.exists())
            with self.assertRaises(ZeroDivisionError), sync.journaled("sync"):
                1 / 0
            self.assertTrue(op.journal_path.exists())  # an exception leaves it, as a kill does
            op.end("2")
        self.assertFalse(op.journal_path.exists())

    def test_the_next_operation_reports_an_interrupted_one(self):
        with sync.Operation("commit") as op:
            sync.journal("describe", summary="Made-up summary")
            key = sync.journal("publish", stage="sync")
            sync.journal_update(key, stage="upload")
            op.steps.clear()  # as if killed: the journal on disk stays as it was
        sync.Operation("commit").journal_path.write_text(json.dumps(
            {"command": "push", "pid": 1, "started": "x", "jj_op": None, "steps": {
                "1": {"kind": "describe", "summary": "Made-up summary"}, "2": {"kind": "publish", "stage": "upload"}}}))
        with mock.patch("sys.stderr", io.StringIO()) as err, sync.Operation("scan", exclusive=False):
            pass
        self.assertIn("`sync.py push` was interrupted", err.getvalue())  # a reader only points at it
        with mock.patch("sys.stderr", io.StringIO()) as err, sync.Operation("sync") as op:
            self.assertFalse(op.journal_path.exists())
        self.assertIn("described @ as 'Made-up summary'", err.getvalue())
        self.assertIn("stopped at its upload stage", err.getvalue())

    def jj_repo(self):
        if not os.access(sync.JJ, os.X_OK):
            self.skipTest("no jj")
        env = {**os.environ, "JJ_USER": "Made Up", "JJ_EMAIL": "made-up@example.com"}
        import subprocess
        run = lambda *a: subprocess.run([sync.JJ, "--quiet", *a], cwd=self.repo, env=env, check=True,
                                        capture_output=True, text=True).stdout
        run("git", "init")
        (self.repo / "feature.txt").write_text("made-up feature\n")
        run("commit", "-m", "Made-up feature")
        return run, env

    def interrupt_hook(self, how, env):
        import subprocess
        return subprocess.run([sys.executable, "-c", HOOK, str(Path(sync.__file__).parent), str(self.state),
                               str(self.repo), how], env=env, capture_output=True, text=True, timeout=60)

    @cost("tool")
    def test_a_killed_commit_hook_leaves_the_working_copy_to_be_put_back(self):
        run, env = self.jj_repo()
        at = lambda: run("log", "--no-graph", "-r", "@", "-T", "change_id ++ ' ' ++ description.first_line()").split()
        committed = run("log", "--no-graph", "-r", "@-", "-T", "change_id")
        self.interrupt_hook("kill", env)
        self.assertEqual(at(), [committed, "Made-up", "feature"])  # the hazard: edits would land in it
        with mock.patch.dict(os.environ, env), mock.patch("sys.stderr", io.StringIO()) as err, \
                mock.patch.object(sync, "log"), sync.Operation("commit") as op:
            self.assertFalse(op.journal_path.exists())
        self.assertIn("started a new change above it", err.getvalue())
        self.assertEqual(len(at()), 1)  # a new, empty change without a description
        self.assertEqual(run("log", "--no-graph", "-r", "@-", "-T", "change_id"), committed)

    @cost("tool")
    def test_a_terminated_commit_hook_puts_the_working_copy_back_itself(self):
        run, env = self.jj_repo()
        committed = run("log", "--no-graph", "-r", "@-", "-T", "change_id")
        r = self.interrupt_hook("term", env)
        self.assertEqual(r.returncode, 143, r.stderr[-2000:])
        self.assertEqual(run("log", "--no-graph", "-r", "@-", "-T", "change_id"), committed)
        self.assertFalse(sync.Operation("x").journal_path.exists())


class Pool(unittest.TestCase):
    """A cold scan or redaction split across processes gives exactly what one process gives."""

    def setUp(self):
        rng = random.Random(23)
        # empty lines, a lone \r, a trailing blank line, and lines long enough to be chunked
        self.text = ("\n\n" + redactor.decoded(made_up_transcript(rng, 3000)) + "\r\n\n"
                     + json.dumps({"text": random_text(rng) * 300}) + "\n\n")
        for patch in (mock.patch.object(redactor, "POOL_MIN_CHARS", 1000),
                      mock.patch.dict(os.environ, {"LLM_TRACES_PROCESSES": "2"})):
            patch.start()
            self.addCleanup(patch.stop)

    def counted(self, key):
        return measure.perf.counters[key]

    def test_redaction_is_the_same_bytes(self):
        digest = hashlib.sha256(b"parallel replay").hexdigest()
        self.text += json.dumps({"text": "https://mirror.invalid/?ref=" + digest}) + "\n"
        expected = redaction_rules.Rules(PAIRS, USER)(self.text)
        self.assertNotIn(digest.encode(), expected)
        r, chunks = MadeUpRedactor(), self.counted("pool chunks")
        self.assertEqual(r(self.text), expected)
        self.assertGreater(self.counted("pool chunks"), chunks)  # it did go to the pool
        for text in ("", "\n", "\n\n", "x", "x\n\n", "\r\n" * 600, "a\rb\x0bc\u2028d\n" * 200):
            self.assertEqual(r(text * 3) if len(text * 3) >= 1000 else r(text), redaction_rules.Rules(PAIRS, USER)(
                text * 3 if len(text * 3) >= 1000 else text), repr(text[:12]))

    def test_findings_are_the_same_and_each_line_is_scanned_once(self):
        plain = redaction_rules.Rules(PAIRS, USER)
        expected = plain.hits_of_text(self.text)
        r, chunks = MadeUpRedactor(), self.counted("pool chunks")
        self.assertEqual(r.raw_hits(self.text), expected)
        self.assertGreater(self.counted("pool chunks"), chunks)
        self.assertEqual(r._seen, plain._seen)  # the same keys, as redactor._line_key gives them
        self.assertEqual(redactor._line_key(self.text.splitlines()[-1]) in r._seen, True)
        chunks = self.counted("pool chunks")
        self.assertEqual(r.raw_hits(self.text + "x\n"), plain.hits_of_text(self.text + "x\n"))
        self.assertEqual(self.counted("pool chunks"), chunks)  # one new line: done here

    def test_a_started_pool_takes_smaller_texts(self):
        mid = "".join(json.dumps({"text": f"line {i} " + "y" * 40}) + "\n" for i in range(12))  # 600-999 chars
        self.assertTrue(500 <= len(mid) < 1000)
        with mock.patch.object(redactor, "POOL_MORE_CHARS", 500):
            r = MadeUpRedactor()
            self.assertEqual(r(mid), redaction_rules.Rules(PAIRS, USER)(mid))
            self.assertIsNone(r._pool)  # too short to start it
            r(self.text)
            chunks = self.counted("pool chunks")
            self.assertEqual(r(mid), redaction_rules.Rules(PAIRS, USER)(mid))
            self.assertEqual(r.raw_hits(mid), redaction_rules.Rules(PAIRS, USER).hits_of_text(mid))
            self.assertEqual(self.counted("pool chunks"), chunks + 2)

    def test_a_worker_with_other_rules_is_not_used(self):
        r = MadeUpRedactor()
        r._loaded = "rules read before an edit"  # the workers read other ones: they refuse
        failures = self.counted("pool failures")
        self.assertEqual(r.raw_hits(self.text), redaction_rules.Rules(PAIRS, USER).hits_of_text(self.text))
        self.assertEqual(self.counted("pool failures"), failures + 1)
        self.assertEqual(r(self.text), redaction_rules.Rules(PAIRS, USER)(self.text))
        self.assertEqual(self.counted("pool failures"), failures + 1)  # not tried again

    def test_one_process_uses_no_pool(self):
        with mock.patch.dict(os.environ, {"LLM_TRACES_PROCESSES": "1"}):
            r = MadeUpRedactor()
            self.assertEqual(r(self.text), redaction_rules.Rules(PAIRS, USER)(self.text))
            self.assertIsNone(r._pool)

    def test_chunks_keep_every_line_in_order(self):
        lines = ["a" * n for n in range(0, 3000, 7)] + [""] * 5
        chunks = redactor._chunks(lines, 3)
        self.assertEqual([line for chunk in chunks for line in chunk], lines)
        self.assertTrue(all(chunks))
        self.assertEqual(redactor._chunks([], 4), [])


class ProfileRules(unittest.TestCase):
    """profile_rules.py, the harness behind performance.md, prints rule names and numbers only."""

    @cost("tool")
    def test_it_prints_every_rule_and_counts_but_none_of_what_matched(self):
        token = "gh" + "p_" + "Q7x" * 12  # made up, assembled here
        address = "203.0." + "113.7"
        lines = [json.dumps({"b": f"token {token}", "a": "x < y"}), json.dumps({"a": f"host {address}"}),
                 json.dumps({"a": "plain é"}, ensure_ascii=False), "not json"]
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "made-up.jsonl.gz"
            log.write_bytes(gzip.compress(("\n".join(lines) + "\n").encode(), mtime=0))
            r = subprocess.run([sys.executable, str(Path(__file__).with_name("profile_rules.py")),
                                "--processes", "2", str(log)], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        for value in (token, address, token[4:12]):
            self.assertNotIn(value, r.stdout + r.stderr)
        for row in ["secret github-token", "secret env-secret", "review public-ip", "email", "all rules",
                    "github-token                       1 (25.0%)", "public-ip                          1 (25.0%)",
                    "bearer                             0 (0.0%)", "scan with the gates", "1 lines not JSON; keys not in sorted order in 1 lines; "
                    "< > or & in 1; non-ASCII in 1", "4 distinct lines in 2 process(es)"]:
            self.assertIn(row, r.stdout)


if __name__ == "__main__":
    unittest.main()
