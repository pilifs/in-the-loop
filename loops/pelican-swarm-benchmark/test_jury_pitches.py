"""Check the worked citations in the Jury guide against the retained text-free scores."""
import csv
from pathlib import Path
import unittest

import jury_card as card


HERE = Path(__file__).parent
JURY = "deb72083687e0d64885eca3386314b7c59c16e4bc2a3dba312c408237e31c469"


def readings(rows, other="duplicate"):
    return {pitch: ((row["Haiku.real"], row["Luna.real"]),
                    (row[f"Haiku.{other}"], row[f"Luna.{other}"]))
            for pitch, row in rows.items()}


def all_yes(pairs):
    return all(card.verdict(*vote) == "Y" for pair in pairs for vote in pair)


def citations(pitches):
    baseline = {n for n, (first, _) in pitches.items() if first == ("YY", "YY")}
    duplicate = {n for n, (_, second) in pitches.items() if second == ("YY", "YY")}
    return baseline, duplicate


class JuryPitches(unittest.TestCase):
    def setUp(self):
        votes = (HERE / "jury-study/votes.csv").read_bytes()
        self.assertEqual(card.pin(votes), JURY)
        parent = (HERE / "roundtable-study/scores.csv").read_bytes()
        reader = csv.DictReader(votes.decode("ascii").splitlines())
        key = "pitch@" + card.pin(parent)
        self.assertEqual(reader.fieldnames[0], key)
        rows = list(reader)
        self.assertEqual([int(row[key]) for row in rows], list(range(1, 951)))
        self.rows = {int(row[key]): row for row in rows}
        self.pitches = readings(self.rows)
        guide = (HERE / "jury.md").read_text(encoding="utf-8")
        exercise = guide.split("### Which pitch can you cite?")[1].split("## Follow the panel")[0]
        self.question, details = exercise.split("<details>")
        self.answer, _ = details.split("</details>")

    def test_check_the_marks_and_citations_in_the_guide(self):
        examples = {n: self.pitches[n] for n in (11, 508)}
        self.assertIn("| Pitch and CSV line | Baseline (`Haiku.real` / `Luna.real`) | "
                      "Read again (`Haiku.duplicate` / `Luna.duplicate`) |", self.question)
        for n, (first, second) in examples.items():
            self.assertTrue(all_yes((first, second)))
            link = f"[{n}, line {n+1}](jury-study/votes.csv#L{n+1})"
            self.assertIn(f"| {link} | {' / '.join(first)} | {' / '.join(second)} |", self.question)
        (baseline,), (duplicate,) = citations(examples)
        self.assertEqual((baseline, duplicate), (508, 11))
        self.assertIn(f"**Cite {baseline} on the baseline and {duplicate} on the duplicate. "
                      "Neither qualifies on both.**", self.answer)
        repeat = readings({n: self.rows[n] for n in examples}, "repeat")
        self.assertEqual(citations(repeat), ({508}, set()))
        self.assertFalse(all_yes(repeat[508]))

    def test_count_pitches_with_four_yes_verdicts(self):
        group = {n: pairs for n, pairs in self.pitches.items() if all_yes(pairs)}
        baseline, duplicate = citations(group)
        changed = {n for n, (a, b) in group.items() if a != b}
        gain, loss = len(duplicate - baseline), len(baseline - duplicate)
        neither = len(changed - baseline - duplicate)
        self.assertEqual((len(group), gain, loss, neither), (579, 45, 56, 38))
        self.assertIn(f"Of {len(self.pitches)} pitches, {len(group)} got an overall yes "
                      "from both models on both readings.", self.answer)
        self.assertIn(f"| What changed within those {len(group)}? | Pitches |", self.answer)
        self.assertIn(f"| Only the duplicate supports the sentence | {gain} |", self.answer)
        self.assertIn(f"| Only the baseline supports the sentence | {loss} |", self.answer)
        self.assertIn(f"| Marks change but neither reading supports the sentence | {neither} |",
                      self.answer)

        self.assertEqual(group[1], (("YY", "YY"), ("YY", "YY")))
        self.assertEqual(group[2], (("YX", "YY"), ("YX", "YY")))
        self.assertEqual(citations({n: group[n] for n in (1, 2)}), ({1}, {1}))
        self.assertEqual(self.pitches[13][0], ("YY", "Y?"))
        self.assertEqual(self.pitches[107][0], ("NY", "NY"))
        self.assertNotIn(13, group)
        self.assertNotIn(107, group)


class CitationControl(unittest.TestCase):
    def test_exchanging_only_the_duplicate_pairs_preserves_totals_but_moves_the_citation(self):
        x, y = ("YX", "YX"), ("YY", "YY")
        before = {11: (x, y), 508: (y, x)}
        after = {11: (x, x), 508: (y, y)}
        for arm in (0, 1):
            self.assertCountEqual([p[arm] for p in before.values()], [p[arm] for p in after.values()])
        for pitches in (before, after):
            self.assertTrue(all(all_yes(p) for p in pitches.values()))
        self.assertEqual(citations(before), ({508}, {11}))
        self.assertEqual(citations(after), ({508}, {508}))


if __name__ == "__main__":
    unittest.main()
