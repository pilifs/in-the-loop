"""The scripted draft and issued contestant surface need no external inputs."""
from hashlib import sha256
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "engine/python")]
import issue
from studio import storyboard


class Pilot(unittest.TestCase):
    def test_a_change_of_title_is_visible_to_the_two_dependent_spreads(self):
        for retitle, expected in [(False, True), (True, False)]:
            h = storyboard(retitle=retitle)
            self.assertEqual(h.nodes["bell/title"].sha256 == h.nodes["moon/title"].sha256, expected)
            self.assertEqual([k for k, n in h.nodes.items() if "title" in n.needs], ["spread-01", "spread-12"])
            self.assertEqual(len(h.claims["book"].evidence), 13)

    def test_only_issued_materials_escape_a_pinned_kit(self):
        fields = {k: "bicycle" for k in issue.FIELDS}
        template = "private\n---\n" + " ".join("{{" + key + "}}" for key in fields) + "\n---\nprivate"
        with tempfile.TemporaryDirectory() as tmp:
            kit, out = Path(tmp) / "kit.zip", Path(tmp) / "entrant"
            with ZipFile(kit, "w") as file:
                file.writestr("organizer/round.md", template)
                file.writestr("organizer/panel", "private")
                file.writestr("packet/extra", "private")
                hashes = []
                for name in issue.PACKET:
                    if name != "SHA256SUMS":
                        file.writestr("packet/" + name, name)
                        hashes.append(sha256(name.encode()).hexdigest() + "  " + name)
                file.writestr("packet/SHA256SUMS", "\n".join(hashes))
            with self.assertRaises(ValueError):
                issue.issue(kit, out, fields)
            with patch.object(issue, "KIT", sha256(kit.read_bytes()).hexdigest()):
                with self.assertRaises(ValueError):
                    issue.issue(kit, out, dict(fields, vehicle="{{unknown}}"))
                issue.issue(kit, out, fields)
                with self.assertRaises(FileExistsError):
                    issue.issue(kit, out, fields)
            self.assertEqual({p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()},
                             {"assignment.md", *("packet/" + n for n in issue.PACKET)})
            self.assertEqual((out / "assignment.md").read_text().split(), list(fields.values()))


if __name__ == "__main__":
    unittest.main()
