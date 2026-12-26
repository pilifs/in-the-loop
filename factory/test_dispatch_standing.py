"""Small policy decisions. Use invented pages, inputs and clocks only."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.base.problem import Problem
from factory.base.refs import key
from factory.rules.pair_dispatch import canonical
from factory.services import dispatch_list as lists, dispatch_prompt as prompt
from factory.services.dispatch_files import Vault


class WorkList(unittest.TestCase):
    def test_only_close_accepts_a_plain_prompt(self):
        def recognize(text):
            return prompt.recognize(dict(hook_event_name="UserPromptSubmit", prompt=text))
        self.assertEqual(recognize("dispatch-close"), ("close", ""))
        self.assertEqual(recognize("dispatch-show L1"), ("show", "L1"))
        for text in ["dispatch-close now", "dispatch-close\nother", "dispatch-open L1", "dispatch-show L0"]:
            self.assertIsNone(recognize(text))
        self.assertIsNone(prompt.expansion(dict(hook_event_name="UserPromptExpansion", command_name="dispatch-close")))

    def test_grant_needs_the_signed_list_and_limits(self):
        book = dict(number="L1", origin=dict(name="Sketch"), entries=["original"])
        grant = dict(format=lists.FORMAT, limits=lists.LIMITS, origin=book["origin"], scope=key(1),
                     start=0, until=86400, authority="message-only", list="L1", book=key(book))
        d = Mock(scope=grant["scope"])
        d.vault.read.return_value = canonical(dict(payload=key(2), signature=key(3)))
        with patch.object(lists, "frozen", return_value=book):
            d.verifier.verify.return_value = grant
            self.assertEqual(lists.verify(d, key(0)), (grant, book))
            for change in [dict(until=72*3600+1), dict(limits=dict(lists.LIMITS, messages=41)),
                           dict(format="pairs.dispatch.permission/1"), dict(book=key("another"))]:
                d.verifier.verify.return_value = dict(grant, **change)
                with self.assertRaises(Problem):
                    lists.verify(d, key(0))

    def test_page_must_match_and_be_shown_from_its_copy(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            d = Mock(vault=Vault(root / "private"))
            page = root / "leaf.md"
            page.write_text("First line\nSecond line")
            entry = dict(title="Trees", pairs=["Birch"],
                         pages=[dict(path=str(page), digest=d.vault.save(page.read_bytes()))])
            book = dict(number="L1", teams={}, entries=dict(Q24=entry))
            lists.intact(d, entry)
            page.write_text("Changed")
            with self.assertRaisesRegex(Problem, "page changed"):
                lists.intact(d, entry)
            listing = "\n".join(lists.describe(d, book))
            self.assertIn("Second line", listing)
            self.assertNotIn("Changed", listing)
