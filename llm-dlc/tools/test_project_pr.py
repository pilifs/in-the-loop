"""A PR keeps its comparison and project scope through generation, setup and lookup."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import brief_queue as queue
import project_pr


URL = "https://github.com/Example/Library/pull/17"
A, B, C, D, E = [format(i, "040x") for i in range(1, 6)]


def metadata(merged=False, count=1):
    return {"number": 17, "merged": merged, "state": "closed" if merged else "open",
            "base": {"repo": {"full_name": "example/library"}, "sha": D}, "head": {"sha": B},
            "merge_commit_sha": E, "title": "Keep the printed column aligned", "commits": count, "changed_files": 1}


def api(routes):
    def get(path):
        return routes[path.removeprefix("example/library/")]
    return get


class ProjectComparison(unittest.TestCase):
    def test_rebased_series_checks_the_entire_patch_and_refuses_an_ambiguous_range(self):
        change = {"filename": "A.java", "status": "modified", "sha": B, "additions": 1, "deletions": 1,
                  "patch": "@@ -4,1 +4,1 @@\n-before\n+after"}
        routes = {"pulls/17": metadata(True, 2), f"commits/{E}": {"sha": E, "parents": [{"sha": C}]},
                  f"commits/{C}": {"sha": C, "parents": [{"sha": A}]}, "pulls/17/files?per_page=100&page=1": [change],
                  f"compare/{C}...{E}": {"merge_base_commit": {"sha": C}, "files": []},
                  f"compare/{A}...{E}": {"merge_base_commit": {"sha": A}, "files": [change]}}
        self.assertEqual(project_pr.comparison(URL, api(routes))["before"], A)
        routes[f"compare/{C}...{E}"]["files"] = [change]
        self.assertEqual(project_pr.comparison(URL, api(routes))["before"], C)
        routes[f"compare/{C}...{E}"]["files"] = []
        routes[f"compare/{A}...{E}"]["files"] = []
        with self.assertRaisesRegex(project_pr.Problem, "does not match"):
            project_pr.comparison(URL, api(routes))

    def test_url_repeat_new_head_and_report_lookup_survive_a_fresh_session(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(queue, "commit"):
            root = Path(tmp)
            urls = root / "list.md"
            urls.write_text(URL + "\n" + URL.lower() + "\n")
            pr = metadata()
            routes = {"pulls/17": pr, f"compare/{D}...{B}": {"merge_base_commit": {"sha": A}}}
            first, = queue.submit_project(root, str(urls), api(routes))
            self.assertEqual((first["before"], first["after"], first["targetTip"]), (A, B, D))
            self.assertEqual(queue.submit_project(root, URL, api(routes))[0]["report"], first["report"])
            self.assertEqual(len(queue.read(root)["entries"]), 1)
            request = json.loads((root / first["setup"]["request"]).read_text())
            self.assertEqual(request["cases"][0]["revisions"], {"parent": A, "fix": B})
            pr["head"]["sha"] = C
            routes[f"compare/{D}...{C}"] = {"merge_base_commit": {"sha": A}}
            second, = queue.submit_project(root, URL, api(routes))
            self.assertEqual(second["previousReport"], first["report"])
            (root / queue.QUEUE).unlink()
            self.assertEqual(queue.project_status(root, URL, B)["report"], first["report"])
            self.assertNotEqual(first["report"], second["report"])

    def test_missing_pin_gets_a_report_and_product_brief_with_link_keeps_its_scope(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(queue, "commit"):
            root = Path(tmp)
            pr = metadata()
            pr["head"] = {}
            row, = queue.submit_project(root, URL, api({"pulls/17": pr}))
            self.assertIn("submitted head", (root / row["report"]).read_text())
            brief = root / "product.md"
            brief.write_text("# Improve the checker\n\nExercise its limitation with " + URL + ".\n")
            entry = queue.make_entry(root, {"entries": []}, brief, over={"setup": "none"})
            self.assertEqual(queue.workflow_name(entry), "Brief Workflow")
            self.assertEqual(queue.steps_of(queue.effective({"defaults": {}}, entry)), queue.STEPS_DOMAIN)


if __name__ == "__main__":
    unittest.main()
