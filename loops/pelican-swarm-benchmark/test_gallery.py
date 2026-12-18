"""Private bookshelf controls. Synthetic answers only."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import gallery
import panel
from providers import Reply
from test_panel import lock


class Bookshelf(unittest.TestCase):
    @patch.object(panel.providers, "invoke", return_value=Reply(text="neither"))
    def test_order_independent_join_relative_links_and_private_output(self, _invoke):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            a, b, judges, failed = [root / name for name in ('a #"<', "b", "panel", "failed")]
            for path, title in [(a, "Silver & Gold"), (b, "Bell")]:
                run = lock(path, title)
                (path / "run.json").write_text(json.dumps(dict(run, agents=10)))
            failed.mkdir()
            (failed / "run.json").write_text(json.dumps(dict(workflow="solo", status="failed")))
            panel.evaluate(a, b, judges)
            output = root / "index.html"
            gallery.gallery(output, [judges, b, failed, a])
            html = output.read_text()
            self.assertEqual(output.stat().st_mode & 0o777, 0o600)
            self.assertIn("1. Silver &amp; Gold<br>2. Bell", html)
            self.assertIn("./a%20%23%22%3C/viewer.html", html)
            self.assertIn("./b/submission/book.pdf", html)
            self.assertIn("Failed runs 1", html)
            self.assertIn("Other cover", html)
            self.assertEqual(html.count("<polyline"), 2)
            self.assertNotIn("Simulate a caregiver", html)
            self.assertNotIn(folder, html)
            with self.assertRaises(FileExistsError):
                gallery.gallery(output, [failed])
            (judges / "results.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "lock mismatch"):
                gallery.gallery(root / "another.html", [judges])


if __name__ == "__main__":
    unittest.main()
