#!/usr/bin/env python3
"""A commit that syncs and checks every session again because a token was refreshed says so (sync.literals_note).

On 2026-12-03 `sync.py commit` took 803 seconds in one workspace and 834 in another, minutes apart. No session had
changed: at 15:46 a wrangler command of another project had refreshed wrangler's OAuth token, the token is one of
the literals the redactor removes, and every cached redaction, scan and check is filed under the literal set
(Redactor.fingerprint), so each workspace's next commit found every cache empty. Nothing said why. These tests show
that the rotating literals are known apart (rotating_literals), that a fingerprint without them stays what it was
through a refresh (lasting_fingerprint), and that the first sync after one names it.

In process, on made-up tokens built from pieces, with a wrangler config and a state folder of the test's own.

Run: python3 -m unittest llm-dlc/tools/test_literals_note.py
"""
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import redactor  # noqa: E402
import trace_literals
import trace_uploader
from factory.older import sync  # noqa: E402

USER = "qzuser"


def token(n: int) -> str:
    return "made" + "up-" + "wrangler-" + f"token-{n:04d}"


class MadeUp(sync.Redactor):
    """sync's Redactor on made-up literals: a home, a secret that stays, and the tokens the made-up wrangler holds."""

    def __init__(self, staying="made" + "up-" + "staying-" + "value-0001"):
        pairs = [("/ho" + "me/" + USER, "~", 0, "home"), (staying, "[REDACTED:local-secret]", 0, "local-secret")]
        pairs += [(v, "[REDACTED:local-secret]", 0, "local-secret") for v in sync.rotating_literals()]
        redactor.Redactor.__init__(self, (sorted(pairs, key=lambda p: -len(p[0])), USER), {})


class LiteralsNote(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.config = self.tmp / "wrangler" / "default.toml"
        self.config.parent.mkdir()
        patched = mock.patch.object(trace_literals, "WRANGLER_CONFIGS", (self.config, self.tmp / "no-such" / "default.toml"))
        patched.start()
        self.addCleanup(patched.stop)
        self.refresh(1)

    def refresh(self, n):
        """What a wrangler command does when its access token has expired: both tokens are new."""
        self.config.write_text(f'oauth_token = "{token(n)}"\nexpiration_time = "2026-12-03T16:46:15Z"\nrefresh_token = "{token(n + 1000)}"\n'
                               'scopes = [ "account:read" ]\n')

    def states(self):
        return redactor.LocalCache(self.tmp / "state" / "sync-cache-made-up.json", "any", trusted=False)

    def test_the_rotating_literals_are_the_tokens_wrangler_keeps_and_they_are_still_redacted(self):
        self.assertEqual(sync.rotating_literals(), [token(1), token(1001)])
        with mock.patch.object(sync, "read_env", return_value={}), mock.patch.object(trace_uploader, "read_r2_credentials", return_value={}), \
                mock.patch.object(trace_uploader, "PURGE_TOKEN", self.tmp / "none"), mock.patch.object(sync, "EXTRA_REDACTIONS", self.tmp / "none"), \
                mock.patch.object(trace_literals, "ORIGINALS_CREDENTIALS", self.tmp / "none"), \
                mock.patch.object(sync, "_cmd", return_value=""), mock.patch.object(sync, "_hostnames", return_value=set()):  # no process is asked
            pairs, _ = sync.personal_literals()
        secrets = [p[0] for p in pairs if p[3] == "local-secret"]
        # with them, the key of the review kinds' finding ids: a secret of this machine like any other
        self.assertEqual(sorted(secrets), sorted([token(1), token(1001), sync.finding_key().hex()]), "as before they were named apart")
        self.config.unlink()
        self.assertEqual(sync.rotating_literals(), [], "no wrangler login: none")

    def test_a_refresh_changes_the_fingerprint_caches_are_filed_under_and_not_the_lasting_one(self):
        before = MadeUp()
        all_, lasting = before.fingerprint(), before.lasting_fingerprint()
        self.assertNotEqual(all_, lasting)
        self.refresh(2)
        after = MadeUp()
        self.assertNotEqual(after.fingerprint(), all_, "the token is a literal: results filed under the old one are not found")
        self.assertEqual(after.lasting_fingerprint(), lasting, "nothing but the rotating tokens changed")
        other = MadeUp(staying="made" + "up-" + "staying-" + "value-0002")
        self.assertNotEqual(other.lasting_fingerprint(), lasting, "a literal a person changed is not a refresh")
        for said in (all_, lasting, after.fingerprint()):
            self.assertTrue(re.fullmatch(r"[0-9a-f]{64}", said), "a digest: no literal is in it")

    def test_the_first_sync_after_a_refresh_says_why_it_syncs_everything_and_the_next_says_nothing(self):
        states = self.states()
        self.assertIsNone(sync.literals_note(MadeUp(), states), "the first sync here: nothing to compare with")
        kept = states.path.with_suffix(".literals.json")
        self.assertEqual(kept.stat().st_mode & 0o777, 0o600)
        self.assertNotIn(token(1), kept.read_text())
        self.assertIsNone(sync.literals_note(MadeUp(), states), "the same literals")
        self.refresh(2)
        said = sync.literals_note(MadeUp(), states)
        self.assertTrue(said.startswith("note  wrangler's OAuth token was refreshed since the last sync here (by any wrangler command on this machine"), said)
        self.assertIn("this command syncs and checks every session again: minutes, once in each workspace", said)
        self.assertNotIn(token(2), said + kept.read_text())
        self.assertIsNone(sync.literals_note(MadeUp(), states), "said once: the caches are of this literal set from here on")
        said = sync.literals_note(MadeUp(staying="made" + "up-" + "staying-" + "value-0002"), states)
        self.assertTrue(said.startswith("note  this machine's protected literals changed since the last sync here"), said)

    def test_a_stand_in_redactor_and_a_cache_with_no_file_keep_and_say_nothing(self):
        states = self.states()
        self.assertIsNone(sync.literals_note(mock.Mock(fingerprint=lambda: "f"), states))
        self.assertFalse(states.path.with_suffix(".literals.json").exists())
        self.assertIsNone(sync.literals_note(MadeUp(), redactor.LocalCache(None, "any")))

    def test_a_sync_prints_the_note_before_it_starts_on_the_sessions(self):
        states = self.states()
        sync.literals_note(MadeUp(), states)
        self.refresh(2)
        printed = []
        with mock.patch.object(sync, "session_transcripts", return_value=[]), mock.patch.object(sync, "running_session", return_value=None), \
                mock.patch.object(sync, "sync_cache", return_value=states), mock.patch.object(sync, "transcript_cache", return_value=redactor.LocalCache(None, "any")), \
                mock.patch.object(sync, "commit_index", side_effect=lambda: printed.append("<the sessions>") or None), \
                mock.patch.object(sync, "journaled", side_effect=AssertionError("as far as this test goes")), \
                mock.patch("builtins.print", side_effect=lambda *a, **k: printed.append(" ".join(map(str, a)))), \
                self.assertRaisesRegex(AssertionError, "as far as this test goes"):
            sync.cmd_sync([], redact=MadeUp(), render=False)
        self.assertEqual(len(printed), 2, printed)
        self.assertTrue(printed[0].startswith("note  wrangler's OAuth token was refreshed"), printed)
        self.assertEqual(printed[1], "<the sessions>")


if __name__ == "__main__":
    unittest.main()
