"""Validation and deterministic local assembly of a picture book."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import art


def book():
    def scene(i):
        return {k: values[i % len(values)] for k, values in art.SCENE.items()}

    return dict(title="Pip & the Moon", cover=scene(0), alternate=scene(1),
                spreads=[dict(scene(i), text=f"Peep {i}! Who’s ringing that bell?")
                         for i in range(12)])


class Press(unittest.TestCase):
    def test_only_plain_text_and_known_scenes_can_go_to_press(self):
        for flaw in [dict(title="Bad <tag/>"), dict(title=""), dict(title="http://ads"),
                     dict(spreads=[]), dict(cover=None), dict(cover=book()["alternate"]),
                     dict(alternate=dict(book()["alternate"], mood="rude"))]:
            with self.assertRaises(ValueError):
                art.validate(dict(book(), **flaw))

    def test_the_transcript_and_press_agree_across_a_replay(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            art.render(path, book(), "bicycle")
            transcript = json.loads((path / "transcript.json").read_text())
            self.assertEqual(list(transcript), [f"{i:02}" for i in range(1, 14)])
            for i, text in transcript.items():
                screen = ET.parse(path / f"{i}.svg")
                self.assertEqual(" ".join(n.text for n in screen.findall(".//{*}text")), text)
            first = (path / "book.pdf").read_bytes()
            self.assertTrue(first.startswith(b"%PDF-"))
            self.assertTrue(b"/Count 13" in first)
            art.render(path, book(), "bicycle")
            self.assertTrue(first == (path / "book.pdf").read_bytes())


if __name__ == "__main__":
    unittest.main()
