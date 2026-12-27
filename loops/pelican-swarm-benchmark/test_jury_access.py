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


TRANSITIONS = {("yes", "yes"): 134, ("no", "yes"): 32, ("no", "no"): 50, ("no", "open"): 1,
               ("open", "yes"): 4, ("open", "open"): 5, ("outside", "outside"): 353}


def transitions(pitches):
    return Counter((p["group"], p["restricted"]) for p in pitches.values())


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
        self.assertEqual(set(data["excluded"]), {"Haiku.bundled", "Luna.bundled"})
        _, narrow = independent(RATINGS, ("closed", "peer", "author", "separate"))
        singles, luna = set(), set()
        for n in expected:
            self.assertEqual(by_id[n]["jury"], jury[n])
            self.assertEqual(by_id[n]["access"], access.get(n))
            results = Counter(access[n]["votes"].values()) if n in access else Counter()
            if results["?"] and results["N"]:
                mixed.add(n)
            group = ("outside" if not results else "yes" if results["Y"] == 10 else
                     "open" if not results["N"] else "no")
            self.assertEqual(by_id[n]["group"], group, n)
            kept = set(narrow[n]["votes"].values()) if n in narrow else set()
            restricted = ("outside" if not kept else "yes" if kept == {"Y"} else
                          "no" if "N" in kept else "open")
            self.assertEqual(by_id[n]["restricted"], restricted, n)
            if results["N"] == 1:
                singles.add(n)
                if access[n]["votes"]["Luna.bundled"] == "N":
                    luna.add(n)
        self.assertEqual((len(singles), len(luna)), (59, 33))
        self.assertEqual({n for n in luna if by_id[n]["restricted"] != "yes"}, {61})
        self.assertEqual(transitions(by_id), TRANSITIONS)
        for n, line, column, mark in [(9, 6, "Luna.bundled", "direct.YN.1"),
                                      (11, 7, "Luna.author", "fixed.YN.1"),
                                      (61, 25, "Haiku.separate", "skip.??.2"),
                                      (330, 124, "Luna.bundled", "direct.?X.1")]:
            row = by_id[n]["access"]
            self.assertEqual((row["line"], row["row"].split(",")[header.split(",").index(column)]), (line, mark))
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


def invented_page(rows):
    invented = ("\n".join(",".join(row) for row in rows) + "\n").encode("ascii")
    original = Path.read_bytes
    with patch.dict(reader.PINS, {RATINGS: reader.replay.digest(invented)}), patch.object(
            Path, "read_bytes", lambda path: invented if path == HERE / RATINGS else original(path)):
        return reader.page(reader.load(HERE))


def example_citation():
    guide = (HERE / "jury.md").read_text(encoding="utf-8")
    section = guide.split("#### Reopen the exact mark")[1]
    return section.split("```text\n")[1].split("\n```")[0].splitlines()


class CitationControl(unittest.TestCase):
    def test_the_guide_references_the_checked_inputs_and_rule(self):
        checked = reader.load(HERE)
        first, pitches = visible(reader.page(checked))
        sentence, cell, fragment = example_citation()
        self.assertEqual(fragment, f"#pelican={first['edition']}&pitch=61&scope=restricted&study=access&column=Luna.bundled")
        row = pitches[61]["access"]
        self.assertEqual(first["excluded"], ["Haiku.bundled", "Luna.bundled"])
        self.assertEqual(row["votes"]["Luna.bundled"], "N")
        raw = row["row"].split(",")[first["access"].split(",").index("Luna.bundled")]
        self.assertEqual(cell, f"Access line {row['line']} · Luna.bundled · {raw} · no · excluded")
        counted = [*pitches[61]["jury"]["votes"].values(),
                   *(v for k, v in row["votes"].items() if k not in first["excluded"])]
        self.assertEqual(Counter(counted), {"Y": 11, "?": 1})
        self.assertIn("Excluding both “Offer while rating” judgments leaves 11 yeses and 1 unresolved reading.", sentence)

        def edition(data):
            return visible(reader.page(data))[0]["edition"]

        self.assertEqual(edition(dict(reversed(checked.items()))), first["edition"])
        with patch.object(reader, "COMPARISON_RULE", "invented-rule"):
            self.assertNotEqual(edition(checked), first["edition"])
        for name in (SCORES, VOTES, RATINGS):
            pins = {**checked["pins"], name: "0" * 64}
            self.assertNotEqual(edition(dict(checked, pins=pins)), first["edition"])

    def test_moving_only_the_marks_moves_the_narrow_answer_and_its_source(self):
        rows = [line.split(",") for line in (HERE / RATINGS).read_text("ascii").splitlines()]
        author, offer = (rows[0].index("Luna." + arm) for arm in ("author", "bundled"))
        for row in rows[5:7]:
            left, right = row[author].split("."), row[offer].split(".")
            left[1], right[1] = right[1], left[1]
            row[author], row[offer] = ".".join(left), ".".join(right)
        changed, after = visible(invented_page(rows))
        self.assertEqual(transitions(after), TRANSITIONS)
        self.assertNotIn(changed["edition"], example_citation()[-1])
        for n, line, group, col, raw in [(9, 6, "no", author, "fixed.YN.1"),
                                         (11, 7, "yes", offer, "direct.YN.1")]:
            row = after[n]["access"]
            self.assertEqual((after[n]["group"], after[n]["restricted"]), ("no", group))
            self.assertEqual((row["line"], row["row"].split(",")[col]), (line, raw))
            self.assertEqual([k for k, v in row["votes"].items() if v == "N"], [rows[0][col]])


    def test_swapping_only_access_ratings_moves_the_citations_even_with_equal_counts(self):
        # An invented edition in memory. Exchange only the ten ratings, retaining
        # both IDs, source lines and chair fields. The CLI accepts no alternative pin.
        rows = [line.split(",") for line in (HERE / RATINGS).read_text("ascii").splitlines()]
        first, second = rows[6], rows[196]
        self.assertEqual((first[0], second[0]), ("11", "508"))
        first[1:11], second[1:11] = second[1:11], first[1:11]
        data, after = visible(invented_page(rows))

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
