"""Locked input checks and the private viewer are independent of live models."""
from hashlib import sha256
import json
import unittest

import replay


def fixture(n):
    query = sha256(b"rows").hexdigest()
    events = [dict(id=str(i), role="artist", parents=[], evidence=[query]) for i in range(n)]
    events[-1]["parents"] = [e["id"] for e in events[:-1]]
    files = {key: sha256(key.encode()).hexdigest()
             for key in (*replay.SCREENS, "alternate.svg", "book.json")}
    return dict(files=files, final_event=events[-1]["id"]), events, [dict(sha256=query)]


class CoverReplay(unittest.TestCase):
    def test_history_needs_actual_calls_queries_and_two_real_covers(self):
        manifest, events, rows = fixture(3)
        h = replay.history(manifest, events, rows, "itl")
        self.assertEqual(h.nodes["source"].needs, ("event/2",))
        self.assertEqual(h.nodes["event/2"].needs, ("event/0", "event/1", "query/"+rows[0]["sha256"]))
        self.assertEqual(h.nodes["cover"].sha256, manifest["files"]["01.svg"])
        self.assertEqual(h.nodes["13.svg"].needs, ("source",))
        manifest["files"]["alternate.svg"] = sha256(b"changed").hexdigest()
        self.assertNotEqual(h.pin, replay.history(manifest, events, rows, "itl").pin)
        with self.assertRaisesRegex(ValueError, "unknown observation"):
            replay.history(manifest, events, [], "itl")
        with self.assertRaisesRegex(ValueError, "unknown observation"):
            replay.history(manifest, events[1:], rows, "itl")

    def test_untrusted_text_stays_inside_viewer_data(self):
        attack = "</script><script>alert(1)</script>"
        rendered = replay.viewer(dict(reason=attack))
        self.assertNotIn(attack, rendered)
        self.assertNotIn("__SCRIPT_HASH__", rendered)
        self.assertNotIn("__STYLE_HASH__", rendered)
        raw = rendered.split('id="data">', 1)[1].split('</script>', 1)[0]
        self.assertEqual(json.loads(raw)["reason"], attack)


if __name__ == "__main__":
    unittest.main()
