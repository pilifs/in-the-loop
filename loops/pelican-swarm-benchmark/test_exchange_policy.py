"""Offline dispatch over repeated texts and votes."""
import unittest

import exchange_policy as policy


def fixture():
    # The first crew stopped at two. The second kept the same book all four times.
    data = dict(exchange="inventory", events={}, cases=[dict(id="story-0001")])
    for i, count in enumerate((2, 4), 1):
        story = f"story-{i+1:04}"
        data["events"][story] = dict(check=dict(passed=True))
        steps = []
        for n in range(1, count+1):
            votes = {}
            for speaker in ("critic", "defender"):
                votes[speaker] = {}
                for slot in ("first", "repeat", "reverse", "again"):
                    key = f"x{slot}{speaker}{n}-{i}"
                    votes[speaker][slot] = key
                    code = "MORE" if count == 4 and speaker == "critic" else "DONE"
                    data["events"][key] = dict(code=code)
            steps.append(dict(n=n, votes=votes, used=dict(critic="first", defender="reverse"),
                              again=n<count, last=story))
        x = dict(branch="hold", rounds=steps, last=story, final=f"exchangevote-{i-1}", ruling="YES")
        data["cases"].append(dict(id=story, exchange=x))
    return data


class ExchangePolicy(unittest.TestCase):
    def test_limits_apply_before_votes_and_keep_book_occurrences_distinct(self):
        data = fixture()
        original = fixture()
        actual = policy.compare(data)
        self.assertEqual(actual["revision"], "inventory")
        self.assertEqual(actual["unsupported"], {})
        self.assertEqual(actual["selected"]["supported_rounds"], 6)
        self.assertEqual(actual["selected"]["yes"], 2)
        self.assertEqual(len(actual["policies"]), 84)
        short = policy.replay(data, "echo", "both", 2, disclose=True)
        self.assertEqual(short["unsupported"], {"exchangevote-1": "story-0003"})
        self.assertEqual(short["stories"][1]["gates"], [])
        self.assertNotIn("chosen", short["stories"][1])
        longer = policy.replay(data, cap=5)
        self.assertEqual(longer["unsupported"], {"xobject5-2": "story-0003"})
        self.assertNotIn("ruling", longer["stories"][1])
        self.assertEqual(data, original)

    def test_the_same_codes_can_drive_dispatch_but_a_new_handoff_needs_fresh_work(self):
        data = fixture()
        fixed = policy.replay(data, "echo")
        self.assertEqual(fixed["unsupported"], {})
        disclosed = policy.replay(data, "echo", disclose=True)
        self.assertEqual(disclosed["unsupported"], {
            "exchangegrill-1": "story-0002", "xobject3-2": "story-0003"})
        stopped, continued = disclosed["stories"]
        self.assertEqual(stopped["chosen"], "story-0002")
        self.assertNotIn("ruling", stopped)
        self.assertEqual(continued["rounds"], 2)
        self.assertNotIn("chosen", continued)
        self.assertEqual(continued["gates"][0]["selected"],
                         {"critic":"xrepeatcritic2-2", "defender":"xagaindefender2-2"})

    def test_opposite_order_and_unclear_votes_change_different_routes(self):
        data = fixture()
        data["events"]["xreversecritic2-1"]["code"] = "?"
        data["events"]["xfirstdefender2-1"]["code"] = "MORE"
        self.assertEqual(policy.replay(data, "reverse")["unsupported"], {})
        self.assertEqual(policy.replay(data, "reverse", "clear")["unsupported"],
                         {"xobject3-1": "story-0002"})
        self.assertEqual(policy.replay(data, "opposite")["unsupported"],
                         {"xobject3-1": "story-0002"})
        self.assertEqual(policy.replay(data, "opposite", "both")["unsupported"],
                         {"exchangevote-1": "story-0003"})
        for args in (dict(vote="other"), dict(rule="some"), dict(cap=3.0), dict(disclose=1)):
            with self.assertRaises(ValueError):
                policy.replay(data, **args)

    def test_portable_policy_paths_match_the_full_replay(self):
        data = fixture()
        preview = policy.scenarios(data)
        self.assertEqual(len(preview["settings"]), 168)
        self.assertLess(len(preview["paths"]), 2*168)
        for settings in preview["settings"]:
            args = {k: settings[k] for k in ("vote", "rule", "cap", "disclose")}
            full = policy.replay(data, **args)
            self.assertEqual(full["selected"], {k: v for k, v in settings.items() if k != "route"})
            for row in full["stories"]:
                path = preview["paths"][settings["route"][row["story"]]]
                for k in ("rounds", "needs", "next", "why", "limit"):
                    self.assertEqual(path.get(k), row.get(k))
                self.assertEqual(path["gates"], [(g["round"], g["selected"]["critic"],
                                                   g["selected"]["defender"], g["again"])
                                                  for g in row["gates"]])
