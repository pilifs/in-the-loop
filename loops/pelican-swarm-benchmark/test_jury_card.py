"""An earlier scorecard and a later independent reading, with invented private fields."""
from io import BytesIO
import unittest

import jury_card as card
from itl_inference import Ledger
from providers import HAIKU, LUNA, TERRA
import scorecard


def case():
    arms = {arm: dict(choice=f"EDIT private {arm}", label="EDIT", position=n,
                      verdict="?" if arm == "absent" else "Y", repeats=False, shared=0)
            for n, arm in enumerate(card.ARMS[:-1], 1)}
    votes = {model: {arm: dict(action="Y", condition="X", verdict="Y",
                               id="private agent", reason="private note") for arm in card.ARMS}
             for model in card.MODELS}
    return dict(author=HAIKU[1], reader=LUNA[1], judge=TERRA[1], spread=7, arms=arms, votes=votes,
                same_input=True, same_output=False, second=None, panel=None)


class JuryCard(unittest.TestCase):
    def setUp(self):
        first = case()
        first["votes"]["Haiku"]["duplicate"].update(condition="N", verdict="N")
        first["votes"]["Luna"]["absent"].update(action="?", verdict="?")
        first["panel"] = dict(arm="duplicate", trigger="split", verdict="?", rounds=2, reason="private")
        self.cases = [first, case()]
        self.scores = scorecard.extract(self.cases)
        self.raw = card.extract(self.cases)

    def test_keep_the_old_assessment_and_all_new_disagreements_without_sending_text(self):
        old, _ = scorecard.decode_rows(self.scores)
        h, data = card.decode_rows(self.raw, self.scores)
        self.assertEqual(len(h), len(old) + 22)
        self.assertEqual(data["scores_revision"], old.revision)
        self.assertTrue(h.export().startswith(old.export()))
        self.assertEqual(data["revision"], h.revision)
        self.assertNotIn(b"private", self.raw)
        self.assertNotIn(b"private agent", h.export())
        self.assertNotIn(b"private note", h.export())
        self.assertNotIn("private", card.encode(data).decode())
        recipient = Ledger.read(BytesIO(h.export()), expected=data["revision"])
        self.assertEqual(card.comparisons(recipient)["duplicate"], dict(changed=1, same=3, unresolved=0))
        self.assertEqual(card.comparisons(recipient)["absent"], dict(changed=0, same=3, unresolved=1))

        first, second = data["cases"]
        key = first["votes"]["Haiku"]["duplicate"]["id"]
        self.assertEqual(h[key]["links"][0][1], "reading/pitch-001-real")
        self.assertEqual(h[key]["facts"]["action"], "Y")
        self.assertEqual(h[key]["facts"]["verdict"], "N")
        self.assertEqual(h["vote/pitch-001-Luna-real"]["facts"]["condition"], "X")
        self.assertEqual(h["vote/pitch-001-Luna-absent"]["gaps"]["original"], "unresolved")
        self.assertEqual(first["panel"]["rounds"], 2)
        self.assertEqual(h[first["panel"]["id"]]["gaps"]["verdict"], "unresolved")
        self.assertIn(key, [p["id"] for p in h.trace(first["panel"]["id"])["path"]])
        self.assertIsNone(second["panel"])
        self.assertIs(h["panel/pitch-002"]["facts"]["sent"], False)
        self.assertEqual(h["panel/pitch-002"]["gaps"]["verdict"], "not selected")

    def test_match_the_exact_scorecard_and_require_every_vote_and_panel_decision(self):
        with self.assertRaisesRegex(ValueError, "pin"):
            card.decode_rows(self.raw, self.scores.replace(b"Haiku", b"Luna"))
        for old, new in [(b"Haiku.real", b"Luna.real"), (b"\n2,", b"\n1,"),
                         (b"YX,", b""), (b"YX,", b"YX,YX,"), (b"YX", b"XY"), (b"YX", b"private"),
                         (b"split", b"control"), (b"split", b"uncertain"), (b"?,2", b"N,3"),
                         (b"-,-,-,-", b"real,control,Y,-"), (b"?,2", b"?,02")]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                card.decode_rows(self.raw.replace(old, new, 1), self.scores)
        with self.assertRaisesRegex(ValueError, "coverage"):
            card.decode_rows(self.raw.split(b"\n2,")[0] + b"\n", self.scores)
        self.cases[0]["votes"]["Haiku"]["duplicate"]["verdict"] = "Y"
        with self.assertRaisesRegex(ValueError, "differs"):
            card.extract(self.cases)

    def test_negative_mark_is_decisive_and_no_condition_differs_from_an_unknown_condition(self):
        self.assertEqual([card.verdict("Y", c) for c in "YN?X"], ["Y", "N", "?", "Y"])
        self.assertEqual([card.verdict("N", c) for c in "YN?X"], ["N"] * 4)
        self.assertEqual([card.verdict("?", c) for c in "YN?X"], ["?", "N", "?", "?"])
        for arm, trigger in [("real", "control"), ("absent", "uncertain")]:
            self.cases[0]["panel"].update(arm=arm, trigger=trigger, rounds=0)
            h, _ = card.decode_rows(card.extract(self.cases), self.scores)
            self.assertEqual(h["panel/pitch-001"]["facts"]["trigger"], trigger)


if __name__ == "__main__":
    unittest.main()
