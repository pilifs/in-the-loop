"""The offline view treats every supplied field as data and links only visible files."""
from base64 import b64encode
from hashlib import sha256
from html import escape
from pathlib import Path
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_html import render
from run_review import Card, Comparison, Phase, Source


class OfflineReview(unittest.TestCase):
    def test_plain_text_cannot_change_page_or_local_filters(self):
        text = '"><script>hello</script>&'
        phase = Phase(text, text, text, 9, 8, [])
        card = Card(text, text, text, text, [], [text], [phase])
        comparison = Comparison(text, [text], [], complete=False)
        page = render(Path.cwd(), text, [card], comparison, [text])
        self.assertNotIn(text, page)
        self.assertIn(f'data-phase="{escape(text)}"', page)
        self.assertIn(f'data-kind="{escape(text)}"', page)
        self.assertIn('9 start records · 8 round returns', page)
        self.assertIn('Partial comparison', page)
        self.assertEqual(page.count('<script>'), 1)
        for tag in ('script', 'style'):
            body, = re.findall(f'<{tag}>(.*?)</{tag}>', page, re.S)
            digest = b64encode(sha256(body.encode()).digest()).decode()
            self.assertIn(f"{tag}-src 'sha256-{digest}'", page)

    def test_links_keep_line_numbers_and_skip_hidden_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'root'
            root.mkdir()
            outside = root.parent / 'private'
            outside.write_text('unavailable content')
            (root / 'alias').symlink_to(outside)
            log = root / 'a & "b".jsonl'
            log.write_text('{}\n')
            visible = Source('event', log.name + ':1', sha256(log.read_bytes()).hexdigest())
            blocked = [Source('hidden', path, 'withheld') for path in
                       ('alias', '../private', str(outside), 'missing', 'https://example.org/report')]
            phase = Phase('case', 'setup', 'prepare', 0, 0, [visible])
            card = Card('one', 'First', 'test', 'Waiting', blocked, phases=[phase])
            page = render(root, 'demo', [card], None, [])
            self.assertEqual(re.findall('href="([^"]+)"', page), [log.as_uri()])
            self.assertIn(escape(visible.path), page)
            self.assertIn(visible.sha256, page)
            self.assertIn('No start recorded', page)
            self.assertEqual(page.count('Source unavailable'), len(blocked))
            self.assertNotIn('withheld', page)
            self.assertNotIn('unavailable content', page)


if __name__ == "__main__":
    unittest.main()
