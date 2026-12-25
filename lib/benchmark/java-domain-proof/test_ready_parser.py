import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ready_parser


class Stages(unittest.TestCase):
    def test_a_run_of_todays_checker_alone_needs_no_baseline_and_the_measurement_still_needs_the_recorded_one(self):
        with tempfile.TemporaryDirectory() as directory:
            tools = Path(directory)
            checker = tools / "new-tree/jvmcontract"
            (tools / "old-tree").mkdir()
            (tools / "old-tree/jvmcontract").write_bytes(b"the build of November")
            documents = {"result.json": {"jvmcontract": {"libTree": "old-tree"}, "sourceCommit": "then"}, "measurement.json": {"checker": "digest of the build of November"}}
            with (patch.dict(ready_parser.os.environ, {"VERIFY_SOURCE_COMMIT": "now"}), patch.object(ready_parser, "read", lambda path: documents[path.name]),
                  patch.object(ready_parser, "SHA", lambda path: "digest of " + path.read_bytes().decode())):
                self.assertEqual(ready_parser.stages(checker), [("baseline", tools / "old-tree/jvmcontract", "then"), ("followup", checker, "now")])
                (tools / "old-tree/jvmcontract").write_bytes(b"another build")
                with self.assertRaises(ValueError):
                    ready_parser.stages(checker)
                # Neither the old binary nor its records are read.
                with patch.object(ready_parser, "read", lambda path: self.fail(f"read {path}")):
                    self.assertEqual(ready_parser.stages(checker, followup_only=True), [("followup", checker, "now")])


if __name__ == "__main__":
    unittest.main()
