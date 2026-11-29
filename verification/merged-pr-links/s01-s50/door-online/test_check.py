"""What check.py says of case 2's released-input output, on made-up documents shaped as the job writes them."""
import importlib.util
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("door_online_check", HERE / "check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

PREFIX = "https://repo.example.invalid/milestone/g/"
PART = {"hosts": ["repo.example.invalid"], "prefix": PREFIX, "stopAbove": 40,
        "files": [PREFIX + "a/2/a-2-sources.jar", PREFIX + "a/2/a-2.jar"]}
LOCAL = {"coordinates": "g:a:1", "state": "partial", "matched": 3, "of": 11, "sources": [{"path": "/made-up/a-1-sources.jar"}]}


class Released(unittest.TestCase):
    def test_a_candidate_refused_at_its_first_request_names_the_host_asked_and_the_hop_it_was_not_let_follow(self):
        # 2026-11-29: repo.spring.io answered the first sources JAR with a redirect to a storage host that no source
        # allows; the fetcher refused the hop before asking it, and the candidate names no file.
        refused = {"coordinates": "g:a:2", "state": "unreadable", "matched": 0, "of": 11, "sources": [], "jars": [], "files": [],
                   "why": "its sources artifact could not be had: unauthorized-source: https://storage.example.invalid/f/7b?x=1"}
        seen = check.released({"state": "no-match", "candidates": [refused, LOCAL]}, PART)
        self.assertEqual(seen["seen"]["hosts"], ["repo.example.invalid"])
        self.assertEqual(seen["seen"]["refusedHops"], ["storage.example.invalid"])
        self.assertEqual(seen["seen"]["requests"], 1)
        self.assertEqual(seen["stops"], [])
        self.assertTrue(seen["seen"]["result"].startswith("the repository did not serve it (unreadable)"))

    def test_a_file_fetched_from_a_host_the_forecast_does_not_name_is_a_stop(self):
        elsewhere = "https://elsewhere.example.invalid/g/a/2/a-2-sources.jar"
        fetched = {"coordinates": "g:a:2", "state": "partial", "matched": 1, "of": 11, "files": [],
                   "sources": [{"path": elsewhere, "bytes": 1}], "jars": []}
        seen = check.released({"state": "no-match", "candidates": [fetched]}, PART)
        self.assertEqual(seen["seen"]["refusedHops"], [])
        self.assertTrue(any("elsewhere.example.invalid" in s for s in seen["stops"]))
        self.assertTrue(any("outside " + PREFIX in s for s in seen["stops"]))


if __name__ == "__main__":
    unittest.main()
