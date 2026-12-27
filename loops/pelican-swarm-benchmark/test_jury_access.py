"""Compare the offline pitch picker with a separate reading of the two CSVs."""
from collections import Counter
import csv
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import jury_access as reader


HERE = Path(__file__).resolve().parent
SCORES = "roundtable-study/scores.csv"
VOTES = "jury-study/votes.csv"
RATINGS = "access-study/ratings.csv"


def visible(page):
    data = json.loads(page.split('<script type="application/json" id="data">')[1].split("</script>")[0])
    return data, {p["pitch"]: p for p in data["pitches"]}


def independent(path, arms):
    lines = (HERE / path).read_text("ascii").splitlines()
    rows = csv.DictReader(lines)
    pitch = rows.fieldnames[0]
    result = {}
    for line, row in enumerate(rows, 2):
        votes = {}
        for model in ("Haiku", "Luna"):
            for arm in arms:
                column = f"{model}.{arm}"
                letters = row[column].split(".")[1] if path == RATINGS else row[column]
                votes[column] = "Y" if letters in ("YY", "YX") else "N" if "N" in letters else "?"
        result[int(row[pitch])] = dict(line=line, row=lines[line-1], votes=votes)
    return lines[0], result


class WiderClaim(unittest.TestCase):
    def test_every_pitch_and_source_cell_in_the_page(self):
        data, by_id = visible(reader.page(reader.load(HERE)))
        header, jury = independent(VOTES, ("real", "duplicate"))
        self.assertEqual(data["jury"], header)
        header, access = independent(RATINGS, ("closed", "peer", "author", "bundled", "separate"))
        self.assertEqual(data["access"], header)
        self.assertEqual(set(access), set(Random(594782).sample(range(1, 951), 380)))
        expected = {n for n, j in jury.items() if set(j["votes"].values()) == {"Y"}}
        self.assertEqual((len(data["pitches"]), len(expected), len(expected & access.keys())), (579, 579, 226))
        self.assertEqual(set(by_id), expected)
        mixed = set()
        for n in expected:
            self.assertEqual(by_id[n]["jury"], jury[n])
            self.assertEqual(by_id[n]["access"], access.get(n))
            results = Counter(access[n]["votes"].values()) if n in access else Counter()
            if results["?"] and results["N"]:
                mixed.add(n)
            group = ("outside" if not results else "yes" if results["Y"] == 10 else
                     "open" if not results["N"] else "no")
            self.assertEqual(by_id[n]["group"], group, n)
        self.assertEqual(Counter(p["group"] for p in by_id.values()), dict(yes=134, no=83, open=9, outside=353))
        self.assertEqual(len(mixed), 7)
        self.assertIn(61, mixed)
        self.assertIsNone(by_id[565]["access"])
        for n, line, group in [(1, 2, "yes"), (11, 7, "no"), (61, 25, "no"), (508, 197, "open")]:
            self.assertEqual((by_id[n]["access"]["line"], by_id[n]["group"]), (line, group))
        self.assertEqual(access[508]["votes"]["Haiku.closed"], "?")
        self.assertTrue(access[508]["row"].endswith(",N"))  # The chair cannot supply a reader verdict.

    def test_all_three_tables_must_be_present_and_pinned(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for name in (SCORES, VOTES, RATINGS):
                (root / name).parent.mkdir()
                (root / name).write_bytes((HERE / name).read_bytes())
            for name in (SCORES, VOTES, RATINGS):
                table = root / name
                table.unlink()
                with self.assertRaises(FileNotFoundError):
                    reader.load(root)
                table.write_bytes(b"other edition")
                with self.assertRaisesRegex(ValueError, "lock mismatch"):
                    reader.load(root)
                table.write_bytes((HERE / name).read_bytes())

    def test_both_parent_references_and_the_full_sample_are_checked_beyond_file_pins(self):
        # Give each damaged fixture its own matching digest. The inner checks must still fail.
        scores = (HERE / SCORES).read_bytes()
        votes = (HERE / VOTES).read_bytes()
        ratings = (HERE / RATINGS).read_bytes()
        parent = reader.replay.digest(scores).encode()
        for name, raw, error in (
            (VOTES, votes.replace(parent, b"other"), "roundtable pin"),
            (RATINGS, ratings.replace(parent, b"other"), "parent pin"),
            (RATINGS, b"\n".join(ratings.split(b"\n")[:1] + ratings.split(b"\n")[2:]), "incomplete access sample"),
            (RATINGS, ratings.replace(b"@594782", b"@594783"), "wrong access row"),
        ):
            with self.subTest(name=name, error=error), patch.dict(reader.PINS, {name: reader.replay.digest(raw)}):
                files = {SCORES: scores, VOTES: votes, RATINGS: ratings, name: raw}
                with patch.object(Path, "read_bytes", lambda path: files[str(path.relative_to(HERE))]):
                    with self.assertRaisesRegex(ValueError, error):
                        reader.load(HERE)


class CitationControl(unittest.TestCase):
    def test_swapping_only_access_ratings_moves_the_citations_even_with_equal_counts(self):
        # An invented edition in memory. Exchange only the ten ratings, retaining
        # both IDs, source lines and chair fields. The CLI accepts no alternative pin.
        rows = [line.split(",") for line in (HERE / RATINGS).read_text("ascii").splitlines()]
        first, second = rows[6], rows[196]
        self.assertEqual((first[0], second[0]), ("11", "508"))
        first[1:11], second[1:11] = second[1:11], first[1:11]
        invented = ("\n".join(",".join(row) for row in rows) + "\n").encode("ascii")
        original = Path.read_bytes
        with patch.dict(reader.PINS, {RATINGS: reader.replay.digest(invented)}), patch.object(
                Path, "read_bytes", lambda path: invented if path == HERE / RATINGS else original(path)):
            data, after = visible(reader.page(reader.load(HERE)))

        self.assertEqual(Counter(p["group"] for p in after.values()), dict(yes=134, no=83, open=9, outside=353))
        self.assertEqual((after[11]["group"], after[508]["group"]), ("open", "no"))
        self.assertEqual(after[61]["group"], "no")
        self.assertEqual(after[61]["access"]["votes"]["Haiku.separate"], "?")
        self.assertEqual(after[61]["access"]["votes"]["Luna.bundled"], "N")
        _, jury = independent(VOTES, ("real", "duplicate"))
        for pitch, line, column, code, vote in [(11, 7, "Haiku.closed", "fixed.Y?.1", "?"),
                                               (508, 197, "Luna.author", "fixed.YN.1", "N")]:
            self.assertEqual(after[pitch]["jury"], jury[pitch])
            citation = after[pitch]["access"]
            self.assertEqual((citation["line"], citation["votes"][column]), (line, vote))
            cells = dict(zip(data["access"].split(","), citation["row"].split(","), strict=True))
            self.assertEqual(cells[column], code)
