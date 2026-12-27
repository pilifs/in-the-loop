"""Expand the reviewed templates against stand-in jobs without invoking any command."""
import json
from pathlib import Path
import shlex
import sys
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import prepare  # noqa: E402


class ManifestOutputs(unittest.TestCase):
    def expand(self):
        # Only templates and the eleven-step specification are read from the checkout.
        maps = {}

        def fixture(rev, path):
            if path.endswith(".manifest.json"):
                raw = (HERE.parents[2] / path).read_bytes()
                manifest = json.loads(raw)
                rows = {r["row"]: {"current": "previous"} for r in manifest["rows"]}
                maps["verification/batches/" + manifest["batch"] + ".json"] = json.dumps({"rows": rows}).encode()
                return raw
            if path.startswith("verification/jobs/"):
                return (HERE.parents[2] / path).read_bytes()
            if path.endswith("/review-heap/I4/result.json"):
                return json.dumps({"job": "review", "answers": {str(i): {"fix": {}} for i in range(10)}}).encode()
            return maps.get(path, b"{}")

        with (mock.patch.object(prepare.compare, "counters"), mock.patch.object(prepare.compare, "registry"),
              mock.patch.object(prepare, "selectors"), mock.patch.object(prepare.pipeline, "validate", return_value=[]),
              mock.patch.object(prepare.pipeline, "resolve", side_effect=lambda commit: commit),      # the made-up commit has this checkout's files
              mock.patch.object(prepare.pipeline, "show", side_effect=lambda commit, path: (HERE.parents[2] / path).read_text())):
            return prepare.recipe("1" * 40, "2026-01-01T00:00:00+00:00", "merged", get=fixture)

    # guards: esc-e378f154e0314c4a807ed5a0a2b804fa
    def test_relabelling_keeps_the_months_part_and_both_table_destinations(self):
        docs, plan = self.expand()
        self.assertEqual(sum(len(p["rows"]) for p in plan["parts"].values()), 76)
        row, = docs["months"]["rows"]
        command = shlex.split(row["override"]["steps"][0]["run"])
        self.assertEqual(command[2:6], ["A5", "merged", "--part", "months"])
        self.assertEqual(row["override"]["outputs"], [prepare.AR + "/runs/merged/A5-months"])
        for table in docs["tables"]["rows"]:
            first, twin = table["override"]["steps"]
            self.assertEqual(shlex.split(first["run"])[3], "merged")
            self.assertEqual(shlex.split(twin["run"])[4], "merged-steps")
            self.assertEqual([path.split("/runs/")[1] for path in table["override"]["outputs"]],
                             ["merged/" + table["row"], "merged-steps/" + table["row"]])

    def test_every_expanded_job_is_checked_before_the_plan_is_returned(self):
        with mock.patch.object(prepare, "check_outputs", wraps=prepare.check_outputs) as seen:
            _, plan = self.expand()
        expected = {(part, row) for part, group in plan["parts"].items() for row in group["rows"]}
        self.assertEqual(seen.call_count, 76)
        self.assertEqual({(call.args[0], call.args[1]["batch"]["row"]) for call in seen.call_args_list}, expected)

    def test_a_command_and_its_promised_folder_must_both_agree_with_the_row(self):
        for part, tool, args, row, folder in (
                ("months", prepare.AR + "/measure.py", "Demo merged --part months", "Demo-months", prepare.AR),
                ("io", prepare.IO + "/measure.py", "merged --case X1", "X1", prepare.IO),
                ("random", "lib/tools/random_arithmetic.py", "--out " + prepare.AR + "/runs/merged/sample", "sample", prepare.AR)):
            with self.subTest(part=part):
                cmd = f"python3 {tool} {args}"
                dest = f"{folder}/runs/merged/{row}"
                def check(run, output):
                    prepare.check_outputs(part, {"steps": [{"run": run}], "outputs": [output], "batch": {"row": row}}, "merged")
                check(cmd, dest)
                with self.assertRaises(ValueError):
                    check(cmd, dest + "-wrong")
                with self.assertRaises(ValueError):
                    check(cmd + "-wrong", dest)
                with self.assertRaises(ValueError):
                    check(cmd + "-wrong", dest + "-wrong")


if __name__ == "__main__":
    unittest.main()
